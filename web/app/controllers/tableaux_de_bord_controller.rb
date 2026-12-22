class TableauxDeBordController < ApplicationController
  def show
    @compte = compte_connecte
    @cles = @compte.cles.vivantes.order(created_at: :desc)
    @cle_creee = flash[:cle_creee] # affichee une seule fois, jamais stockee
    response.set_header("Cache-Control", "no-store") if @cle_creee
    @consommation_mois = @compte.mots_consommes_ce_mois
    @recentes = @compte.consommations.order(created_at: :desc).limit(10)
  end
end
