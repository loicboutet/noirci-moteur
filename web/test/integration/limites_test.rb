require "test_helper"

class LimitesTest < ActionDispatch::IntegrationTest
  setup do
    @compte = Compte.create!(email: "limites@exemple.fr", mot_de_passe: "motdepasse123")
    _cle, secret = Cle.emettre(compte: @compte)
    @entetes = { "Authorization" => "Bearer #{secret}" }
  end

  test "la connexion est limitee par adresse" do
    10.times { |i| post connexion_path, params: { email: "a#{i}@exemple.fr", mot_de_passe: "x" } }
    assert_response :unprocessable_entity
    post connexion_path, params: { email: "autre@exemple.fr", mot_de_passe: "x" }
    assert_response :too_many_requests
  end

  test "la connexion est limitee par compte vise, meme depuis plusieurs adresses" do
    11.times do |i|
      post connexion_path, params: { email: @compte.email, mot_de_passe: "x" },
                           headers: { "REMOTE_ADDR" => "203.0.113.#{i}" }
    end
    assert_response :too_many_requests
  end

  test "l'inscription est limitee" do
    6.times do |i|
      post inscription_path, params: { compte: { email: "n#{i}@exemple.fr", mot_de_passe: "court" } }
    end
    assert_response :too_many_requests
  end

  test "l'API est limitee par compte" do
    (V1::BaseController::APPELS_PAR_COMPTE + 1).times do |i|
      delete "/v1/restore/inconnu", headers: @entetes.merge("REMOTE_ADDR" => "203.0.113.#{i}")
    end
    assert_response :too_many_requests
    assert_equal "60", response.headers["Retry-After"]
  end

  test "l'API refuse un texte trop long en donnant la limite, sans le facturer" do
    assert_no_difference "Consommation.count" do
      %w[/v1/anonymize /v1/detect /v1/restore].each do |route|
        post route, params: { texte: "a" * (Moteur::TEXTE_MAX + 1), correspondances: { tokens: {} } },
                    headers: @entetes, as: :json
        assert_response :content_too_large, route
        assert_match "20000", response.parsed_body["erreur"]
      end
    end
  end

  test "un corps de plus d'un mega-octet est refuse avant lecture" do
    post "/v1/detect", params: { texte: "a" * PlafondDeCorps::OCTETS_MAX }, headers: @entetes, as: :json
    assert_response :content_too_large
    assert_match "1 Mo", response.body
  end
end
