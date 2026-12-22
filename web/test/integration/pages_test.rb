require "test_helper"

class PagesTest < ActionDispatch::IntegrationTest
  PAGES = %w[/ /mesures /telechargements /inscription /connexion /mentions-legales /confidentialite /conditions].freeze

  test "chaque page a son head complet et les liens legaux en pied" do
    PAGES.each do |chemin|
      get chemin
      assert_response :success, chemin
      assert_select "title"
      assert_select "meta[name=description]"
      assert_select "link[rel=canonical][href=?]", "http://www.example.com#{chemin}"
      assert_select "meta[property='og:title']"
      assert_select "meta[property='og:image'][content=?]", "http://www.example.com/og.png"
      assert_select "footer a[href=?]", mentions_legales_path
      assert_select "footer a[href=?]", confidentialite_path
      assert_select "footer a[href=?]", conditions_path
    end
  end

  test "les mentions legales reprennent la societe" do
    get mentions_legales_path
    [ "LLNSB", "892 087 271 00011", "FR09892087271", "Paris B 892 087 271" ].each do |valeur|
      assert_match valeur, response.body
    end
  end

  test "robots et sitemap portent l'adresse du site" do
    get "/robots.txt"
    assert_match "Sitemap: http://www.example.com/sitemap.xml", response.body
    get "/sitemap.xml"
    assert_match "<loc>http://www.example.com/mesures</loc>", response.body
  end

  test "une seule adresse officielle, quelle que soit celle du visiteur" do
    ENV["ADRESSE_OFFICIELLE"] = "https://noirci.fr"
    get mesures_path
    assert_select "link[rel=canonical][href=?]", "https://noirci.fr/mesures"
    get "/sitemap.xml"
    assert_match "<loc>https://noirci.fr/mesures</loc>", response.body
    get "/robots.txt"
    assert_match "Sitemap: https://noirci.fr/sitemap.xml", response.body
  ensure
    ENV.delete("ADRESSE_OFFICIELLE")
  end

  test "les pages d'erreur sont en francais et les icones presentes" do
    %w[400 404 406-unsupported-browser 422 500].each do |nom|
      assert_match 'lang="fr"', Rails.public_path.join("#{nom}.html").read, nom
    end
    %w[icon.svg icon.png og.png].each { |f| assert Rails.public_path.join(f).exist?, f }
  end

  test "la page de mesures lit ses chiffres et ses liens dans mesures.yml" do
    valeurs = YAML.load_file(Rails.root.join("config", "mesures.yml"))
    get mesures_path
    valeurs["jeux"].each { |jeu| assert_select "dd", text: jeu["fuite"] }
    valeurs.dig("comparaison", "lignes").each { |ligne| assert_select "td", text: ligne["nom"] }
    assert_select "a[href=?]", valeurs.dig("liens", "modele")
    assert_no_match "@@", response.body
    assert_no_match(/seront ajoutés/, response.body)
  end

  # le depot de travail reste prive : seul l'instantane public se cite
  test "les pages renvoient au depot public, jamais au depot de travail" do
    [ racine_path, mesures_path, telechargements_path, mentions_legales_path ].each do |page|
      get page
      assert_select "a[href=?]", "https://github.com/loicboutet/noirci-moteur"
      assert_no_match(%r{github\.com/loicboutet/noirci["/]}, response.body)
    end
  end

  test "les mentions legales nomment le directeur de la publication" do
    get mentions_legales_path
    assert_match(/Directeur de la publication : \S+/, response.body)
  end

  test "aucun chiffre de mesure n'est ecrit en dur dans les vues" do
    vues = Dir[Rails.root.join("app", "views", "**", "*.erb")].map { |f| File.read(f) }.join
    assert_no_match(/\d,\d+ ?%|\d+ Mo\b|millisecondes|\d millions de dénominations/, vues.gsub("1 Mo", ""))
  end

  test "l'essai rend le texte du visiteur echappe, chevrons compris" do
    post essai_path, params: { texte: "Voir <b>Claire Baudry</b> demain." }, as: :turbo_stream
    assert_match "&lt;b&gt;", response.body
    assert_match(/<span class="jeton">PERSON_1<\/span>/, response.body)
  end
end
