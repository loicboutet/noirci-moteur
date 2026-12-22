require "test_helper"

# Le service promet de ne rien conserver des textes : les journaux non plus.
# Ces tests lisent ce que Rails ecrit vraiment, au niveau le plus bavard.
class JournauxTest < ActionDispatch::IntegrationTest
  TEXTE = "Bonjour Ysolde Kervadec, le devis de 25 000 € est validé."

  setup do
    @compte = Compte.create!(email: "journal@exemple.fr", mot_de_passe: "motdepasse123")
    _cle, @secret = Cle.emettre(compte: @compte)
    @entetes = { "Authorization" => "Bearer #{@secret}" }
  end

  test "l'essai n'ecrit pas le texte" do
    journal = journal_de { post essai_path, params: { texte: TEXTE }, as: :turbo_stream }
    assert_response :success
    assert_muet journal
  end

  test "l'API n'ecrit pas le texte, en formulaire comme en JSON" do
    journal = journal_de do
      post v1_anonymize_path, params: { texte: TEXTE }, headers: @entetes
      post v1_anonymize_path, params: { texte: TEXTE }, headers: @entetes, as: :json
      post v1_detect_path, params: { texte: TEXTE }, headers: @entetes, as: :json
    end
    assert_response :success
    assert_muet journal
  end

  test "un parametre inconnu n'est pas ecrit, ni sa valeur ni son nom" do
    journal = journal_de do
      post v1_detect_path, params: { texte: "ok", nouveau: "Kervadec", "Ysolde" => "1" }, headers: @entetes, as: :json
    end
    assert_muet journal
  end

  test "la table de correspondance et la reference de dossier ne sont pas ecrites" do
    post v1_anonymize_path, params: { texte: TEXTE, sans_etat: 1 }, headers: @entetes, as: :json
    correspondances = response.parsed_body["correspondances"]
    post v1_anonymize_path, params: { texte: TEXTE }, headers: @entetes, as: :json
    dossier = response.parsed_body["dossier_id"]

    journal = journal_de do
      post v1_restore_path, params: { texte: "PERSON_1", correspondances: correspondances }, headers: @entetes, as: :json
      post v1_restore_path, params: { texte: "PERSON_1", dossier_id: dossier }, headers: @entetes
      delete "/v1/restore/#{dossier}", headers: @entetes
    end
    assert_response :no_content
    assert_muet journal
    assert_no_match dossier, journal
  end

  test "un corps JSON mal forme repond 400 sans etre recopie" do
    journal = journal_de do
      post v1_anonymize_path, params: %({"texte": "Ysolde Kervadec),
                              headers: @entetes.merge("Content-Type" => "application/json")
    end
    assert_response :bad_request
    assert_equal "corps JSON illisible", response.parsed_body["erreur"]
    assert_muet journal
  end

  test "un formulaire mal encode n'est pas recopie dans le journal" do
    journal = journal_de do
      post v1_anonymize_path, params: "texte=Ysolde Kervadec 10%",
                              headers: @entetes.merge("Content-Type" => "application/x-www-form-urlencoded")
    end
    assert_response :bad_request
    assert_muet journal
  end

  test "les rapports d'erreur ne portent aucun parametre" do
    post v1_detect_path, params: { texte: TEXTE, autre: "Kervadec" }, headers: @entetes, as: :json
    assert_equal({ "controller" => "v1/detections", "action" => "create" },
                 request.filtered_parameters.except("format"))
  end

  test "la cle neuve n'apparait ni dans l'adresse ni dans le journal" do
    post connexion_path, params: { email: @compte.email, mot_de_passe: "motdepasse123" }
    journal = journal_de do
      post cles_path, params: { libelle: "Production" }
      follow_redirect!
    end
    assert_no_match(/nrc_[A-Za-z0-9]{40}/, journal)
  end

  private

  def journal_de
    sortie = StringIO.new
    ecouteur = ActiveSupport::Logger.new(sortie, level: :debug)
    niveaux = Rails.logger.broadcasts.map(&:level)
    Rails.logger.broadcast_to(ecouteur)
    Rails.logger.level = :debug
    yield
    sortie.string.dup.force_encoding("UTF-8").scrub
  ensure
    Rails.logger.stop_broadcasting_to(ecouteur)
    Rails.logger.broadcasts.zip(niveaux).each { |journal, niveau| journal.level = niveau }
  end

  def assert_muet(journal)
    assert_match "Processing by", journal, "le journal n'a rien capture"
    assert_no_match(/Ysolde|Kervadec|25 000/, journal)
  end
end
