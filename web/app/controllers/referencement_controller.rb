# robots.txt et sitemap : servis par l'application pour porter l'adresse du
# site qui les sert, sans domaine en dur.
class ReferencementController < ActionController::Base
  PAGES = %i[racine mesures telechargements inscription mentions_legales confidentialite conditions].freeze

  def robots
    render plain: "User-agent: *\nDisallow: /espace\nDisallow: /v1/\n\nSitemap: #{request.base_url}/sitemap.xml\n"
  end

  def sitemap
    pages = Paiement.actif? ? PAGES + %i[conditions_de_vente] : PAGES
    @adresses = pages.map { |page| public_send("#{page}_url") }
    render formats: :xml
  end
end
