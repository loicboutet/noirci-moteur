# robots.txt et sitemap : servis par l'application pour porter l'adresse du
# site qui les sert, sans domaine en dur.
class ReferencementController < ActionController::Base
  helper ApplicationHelper
  PAGES = %i[racine mesures telechargements inscription mentions_legales confidentialite conditions].freeze

  def robots
    render plain: "User-agent: *\nDisallow: /espace\nDisallow: /v1/\n\nSitemap: #{helpers.adresse_officielle}/sitemap.xml\n"
  end

  def sitemap
    pages = Paiement.ouverte? ? PAGES + %i[conditions_de_vente] : PAGES
    @adresses = pages.map { |page| helpers.adresse_officielle + public_send("#{page}_path") }
    render formats: :xml
  end
end
