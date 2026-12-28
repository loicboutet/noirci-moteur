require "test_helper"

# Parcours complet d'un visiteur : il essaie sans compte, il s'inscrit, il
# reçoit une clé, il appelle l'API. Les exemples sont entièrement inventés,
# aucun nom de client réel n'apparaît ici.
class ParcoursTest < ActionDispatch::IntegrationTest
  TEXTE = "Bonjour Claire Baudry, le devis de 25 000 € pour la Verrerie " \
          "Delaunay est validé. Vous pouvez me joindre au 06 12 34 56 78 " \
          "ou sur c.baudry@verrerie-delaunay.fr."

  test "la landing est publique et propose l'essai" do
    get racine_path
    assert_response :success
    assert_select "form#formulaire-essai"
    assert_select "h1"
  end

  test "la page de mesures est publique" do
    get mesures_path
    assert_response :success
  end

  test "la page de telechargement liste les paquets avec leurs empreintes" do
    get telechargements_path
    assert_response :success
    assert_match "noirci-complet-linux-x86_64", response.body
    assert_match(/sha256 [0-9a-f]{64}/, response.body,
                 "un binaire distribue sans empreinte verifiable demande une confiance aveugle")
  end

  test "les paquets sont reellement telechargeables" do
    # les paquets ne sont pas versionnes : l'image de production les fabrique, et ecrit le vrai manifeste
    skip "paquets non construits (voir Dockerfile)" unless Rails.public_path.join("telechargements").exist?

    manifeste = JSON.parse(Rails.root.join("config", "telechargements.json").read)
    manifeste.each_value do |paquet|
      fichier = Rails.public_path.join(paquet["chemin"].delete_prefix("/"))
      assert fichier.exist?, "paquet annonce mais absent : #{paquet['chemin']}"
      assert_equal paquet["octets"], fichier.size,
                   "la taille annoncee ne correspond pas au fichier servi"
    end
  end

  test "l'essai fonctionne sans compte et n'enregistre rien" do
    assert_no_difference [ "Compte.count", "Coffre.count", "Consommation.count" ] do
      post essai_path, params: { texte: TEXTE }, as: :turbo_stream
    end
    assert_response :success
    assert_match "PERSON_1", response.body
    assert_no_match(/Claire Baudry/, response.body.split("Voir la correspondance").first)
  end

  test "l'essai laisse les dates et les montants en clair, sauf si la case est cochee" do
    texte = "Claire Baudry, née le 12/03/1975, règle 25 000 € le 14/11/2026."
    post essai_path, params: { texte: texte }, as: :turbo_stream
    visible = response.body.split("Voir la correspondance").first
    assert_match "25 000 €", visible
    assert_match "14/11/2026", visible
    assert_no_match "12/03/1975", visible, "une date de naissance reste masquee"
    assert_match "2 dates ou montants laissés en clair", visible

    post essai_path, params: { texte: texte, dates_montants: "1" }, as: :turbo_stream
    visible = response.body.split("Voir la correspondance").first
    assert_no_match(/25 000 €|14\/11\/2026|12\/03\/1975|laissés en clair/, visible)
  end

  test "l'essai refuse un texte trop long plutot que de le tronquer" do
    post essai_path, params: { texte: "a " * 2_000 }, as: :turbo_stream
    assert_response :success
    assert_match(/limité/, response.body)
  end

  test "l'essai accepte un texte sans donnee personnelle" do
    post essai_path, params: { texte: "Le taux de conversion progresse." }, as: :turbo_stream
    assert_response :success
    assert_match(/Aucune donnée personnelle/, response.body)
  end

  test "inscription, cle offerte, puis appel API reussi" do
    assert_difference "Compte.count", 1 do
      post inscription_path, params: { compte: { email: "essai@exemple.fr",
                                                 mot_de_passe: "motdepasse123" } }
    end
    compte = Compte.last
    assert_equal 1, compte.cles.count, "une premiere cle doit etre emise a l'inscription"

    assert_no_match(/nrc_|cle_creee/, response.location, "la cle ne doit pas passer par l'adresse")
    secret = flash[:cle_creee]
    follow_redirect!
    assert_response :success
    assert_match secret, response.body, "la cle doit etre affichee une fois"
    assert_equal "no-store", response.headers["Cache-Control"]

    get tableau_de_bord_path
    assert_no_match secret, response.body, "la cle ne doit pas reapparaitre"

    post v1_anonymize_path, params: { texte: TEXTE },
                            headers: { "Authorization" => "Bearer #{secret}" }
    assert_response :created
    corps = JSON.parse(response.body)
    assert_no_match(/Claire Baudry/, corps["texte"])
    assert_equal Consommation.compter_mots(TEXTE), corps["mots_factures"]
  end

  test "le mot de passe trop court est refuse" do
    assert_no_difference "Compte.count" do
      post inscription_path, params: { compte: { email: "court@exemple.fr", mot_de_passe: "court" } }
    end
    assert_response :unprocessable_entity
  end

  test "connexion, espace client, creation et revocation de cle" do
    compte = Compte.create!(email: "client@exemple.fr", mot_de_passe: "motdepasse123")

    post connexion_path, params: { email: "client@exemple.fr", mot_de_passe: "motdepasse123" }
    assert_redirected_to tableau_de_bord_path

    get tableau_de_bord_path
    assert_response :success
    assert_match "20 000", response.body # mots offerts restants

    assert_difference "compte.cles.count", 1 do
      post cles_path, params: { libelle: "Production" }
    end
    cle = compte.cles.last
    assert_match(/\Anrc_/, cle.prefixe)

    delete cle_path(cle)
    assert cle.reload.revoquee?
  end

  test "un mauvais mot de passe ne dit pas si le compte existe" do
    Compte.create!(email: "client@exemple.fr", mot_de_passe: "motdepasse123")

    post connexion_path, params: { email: "client@exemple.fr", mot_de_passe: "faux" }
    reponse_compte_connu = response.body

    post connexion_path, params: { email: "inconnu@exemple.fr", mot_de_passe: "faux" }
    assert_equal reponse_compte_connu, response.body,
                 "les deux echecs doivent etre indiscernables"
  end

  test "l'espace client est ferme aux visiteurs" do
    get tableau_de_bord_path
    assert_redirected_to connexion_path
  end
end
