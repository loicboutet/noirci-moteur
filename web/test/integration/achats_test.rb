require "test_helper"

class AchatsTest < ActionDispatch::IntegrationTest
  CLES = { secret_key: "sk_test_factice", webhook_secret: "whsec_factice" }.freeze
  OUVERTE = CLES.merge(ouverte: "oui").freeze

  setup do
    Paiement.reglages = {}
    @compte = Compte.create!(email: "achat@exemple.fr", mot_de_passe: "motdepasse123")
    post connexion_path, params: { email: @compte.email, mot_de_passe: "motdepasse123" }
  end

  teardown { Paiement.reglages = nil }

  test "sans cle Stripe, rien n'est propose ni accepte" do
    get racine_path
    assert_no_match(/4,50|22,50|Au détail|En volume|Deux fois moins cher/, response.body)
    assert_match "Chez vous", response.body
    get tableau_de_bord_path
    assert_no_match(/Acheter des mots|mots achetés/, response.body)
    post achats_path, params: { pack: "detail", accepte: "1" }
    assert_response :not_found
    get conditions_de_vente_path
    assert_response :not_found
    post webhook_stripe_path, params: "{}"
    assert_response :not_found
  end

  # poser les cles dans GitHub ne doit pas ouvrir la vente (#4434)
  test "avec les cles mais la vente fermee, rien n'est propose ni accepte" do
    [ nil, "", "non", "OUI", "true" ].each do |valeur|
      Paiement.reglages = CLES.merge(ouverte: valeur, compte_essai: "")
      verifier_vente_invisible
    end
  end

  test "vente fermee, le compte d'essai achete et lui seul voit les prix" do
    Paiement.reglages = CLES.merge(ouverte: "non", compte_essai: @compte.id.to_s)
    get tableau_de_bord_path
    assert_select "form[action=?] button[name=pack]", achats_path, 2
    get conditions_de_vente_path
    assert_response :success
    demandes = []
    avec_stripe_simule(demandes) { post achats_path, params: { pack: "detail", accepte: "1" } }
    assert_equal 1, demandes.size
    notifier
    assert_equal 1_000_000, @compte.reload.credits_mots
    get "/sitemap.xml"
    assert_no_match "conditions-de-vente", response.body

    delete deconnexion_path
    get racine_path
    assert_no_match(/4,50|22,50/, response.body)
    get conditions_de_vente_path
    assert_response :not_found

    autre = Compte.create!(email: "autre@exemple.fr", mot_de_passe: "motdepasse123")
    post connexion_path, params: { email: autre.email, mot_de_passe: "motdepasse123" }
    verifier_vente_invisible
  end

  test "vente ouverte, les deux packs sont affiches" do
    Paiement.reglages = OUVERTE
    get racine_path
    assert_match "4,50 € TTC", response.body
    assert_match "22,50 € TTC", response.body
    get tableau_de_bord_path
    assert_select "form[action=?] button[name=pack]", achats_path, 2
    assert_select "input[name=accepte][required]"
  end

  test "l'achat ouvre une session Stripe au bon montant, sans rien crediter" do
    Paiement.reglages = OUVERTE
    demandes = []
    avec_stripe_simule(demandes) { post achats_path, params: { pack: "volume", accepte: "1" } }

    assert_redirected_to "https://checkout.stripe.com/c/essai"
    assert_equal 2_250, demandes.first[:line_items].first[:price_data][:unit_amount]
    assert_equal [ "txr_essai" ], demandes.first[:line_items].first[:tax_rates]
    assert_equal({ enabled: true }, demandes.first[:invoice_creation])
    assert_equal "payment", demandes.first[:mode]
    assert_equal 0, @compte.reload.credits_mots
  end

  test "sans la case cochee, aucune session Stripe n'est ouverte" do
    Paiement.reglages = OUVERTE
    demandes = []
    avec_stripe_simule(demandes) { post achats_path, params: { pack: "volume" } }
    assert_redirected_to tableau_de_bord_path
    assert_empty demandes
  end

  test "les conditions de vente reprennent les prix et le vendeur" do
    Paiement.reglages = OUVERTE
    get conditions_de_vente_path
    assert_response :success
    Pack.tous.each { |pack| assert_match ApplicationController.helpers.euros(pack.centimes), response.body }
    assert_match "892 087 271", response.body
    get "/sitemap.xml"
    assert_match "conditions-de-vente", response.body
  end

  # Stripe refuse un paiement en euros sous 0,50 €
  test "chaque pack est au-dessus du minimum de Stripe" do
    Pack.tous.each { |pack| assert_operator pack.centimes, :>=, 50, pack.cle }
  end

  test "le webhook signe credite une seule fois, meme rejoue" do
    Paiement.reglages = CLES
    assert_difference "Achat.count", 1 do
      2.times { notifier }
    end
    assert_response :ok
    assert_equal 1_000_000, @compte.reload.credits_mots
  end

  test "une signature fausse est refusee" do
    Paiement.reglages = CLES
    notifier(secret: "whsec_autre")
    assert_response :bad_request
    assert_equal 0, @compte.reload.credits_mots
  end

  test "un paiement non regle ne credite rien" do
    Paiement.reglages = CLES
    notifier(payment_status: "unpaid")
    assert_equal 0, @compte.reload.credits_mots
  end

  test "un montant qui ne correspond pas au pack n'est pas credite" do
    Paiement.reglages = CLES
    assert_raises(RuntimeError) { notifier(amount_total: 1) }
    assert_equal 0, @compte.reload.credits_mots
  end

  private

  def verifier_vente_invisible
    [ racine_path, tableau_de_bord_path, conditions_path, confidentialite_path, "/sitemap.xml" ].each do |page|
      get page
      assert_response :success
      assert_no_match(/4,50|22,50|Acheter des mots|Achat de mots|conditions-de-vente/, response.body, page)
    end
    demandes = []
    avec_stripe_simule(demandes) { post achats_path, params: { pack: "detail", accepte: "1" } }
    assert_response :not_found
    assert_empty demandes
    get conditions_de_vente_path
    assert_response :not_found
  end

  def notifier(secret: CLES[:webhook_secret], **champs)
    corps = JSON.generate(
      id: "evt_1", object: "event", type: "checkout.session.completed",
      data: { object: { id: "cs_1", object: "checkout.session", payment_status: "paid",
                        client_reference_id: @compte.id.to_s, metadata: { pack: "detail" },
                        amount_total: 450, currency: "eur" }.merge(champs) }
    )
    instant = Time.now
    signature = Stripe::Webhook::Signature.compute_signature(instant, corps, secret)
    post webhook_stripe_path, params: corps,
         headers: { "Content-Type" => "application/json",
                    "Stripe-Signature" => Stripe::Webhook::Signature.generate_header(instant, signature) }
  end

  # aucun appel reseau : on remplace la creation de session le temps du bloc
  def avec_stripe_simule(demandes)
    original = Stripe::Checkout::Session.method(:create)
    Stripe::Checkout::Session.define_singleton_method(:create) do |params, _options|
      demandes << params
      Struct.new(:url).new("https://checkout.stripe.com/c/essai")
    end
    taux = Paiement.method(:taux_tva)
    Paiement.define_singleton_method(:taux_tva) { "txr_essai" }
    yield
  ensure
    Paiement.define_singleton_method(:taux_tva, taux)
    Stripe::Checkout::Session.define_singleton_method(:create, original)
  end
end
