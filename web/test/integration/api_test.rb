require "test_helper"

class ApiTest < ActionDispatch::IntegrationTest
  TEXTE = "Bonjour Claire Baudry, le devis de 25 000 € est validé."

  setup do
    compte = Compte.create!(email: "api@exemple.fr", mot_de_passe: "motdepasse123")
    _cle, secret = Cle.emettre(compte: compte)
    @entetes = { "Authorization" => "Bearer #{secret}" }
  end

  test "l'exemple de l'accueil marche tel quel, en formulaire et en JSON" do
    [ {}, { as: :json } ].each do |options|
      post "/v1/anonymize", params: { texte: TEXTE }, headers: @entetes, **options
      assert_response :created
      assert_equal "Bonjour PERSON_1, le devis de AMOUNT_1 est validé.", response.parsed_body["texte"]
      assert_equal 2, response.parsed_body["entites"]
      assert_equal 11, response.parsed_body["mots_factures"]
    end
  end

  test "l'exemple porte l'adresse du site qui sert la page" do
    host! "noirci.exemple.test"
    https!
    get racine_path
    assert_match "curl -X POST https://noirci.exemple.test/v1/anonymize", response.body
    assert_match "--data-urlencode", response.body
  end

  test "aller et retour en formulaire avec la table renvoyee" do
    post "/v1/anonymize", params: { texte: TEXTE, sans_etat: "1" }, headers: @entetes
    post "/v1/restore", headers: @entetes,
         params: { texte: response.parsed_body["texte"], correspondances: response.parsed_body["correspondances"] }
    assert_equal TEXTE, response.parsed_body["texte"]
  end

  test "sans_etat=0 veut dire non" do
    assert_difference "Coffre.count", 1 do
      post "/v1/anonymize", params: { texte: TEXTE, sans_etat: "0" }, headers: @entetes
    end
  end

  test "un texte qui n'en est pas un donne une erreur 400" do
    post "/v1/anonymize", params: { texte: [ "a" ] }, headers: @entetes, as: :json
    assert_response :bad_request
  end

  test "un solde insuffisant ne debite rien" do
    Compte.last.consommations.create!(mots: Compte::OFFERT_PAR_MOIS, route: "test")
    assert_no_difference "Consommation.count" do
      post "/v1/detect", params: { texte: TEXTE }, headers: @entetes
    end
    assert_response :payment_required
  end
end
