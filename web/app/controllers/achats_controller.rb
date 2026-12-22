# Depart vers la page de paiement de Stripe. Rien n'est credite ici : seul le
# webhook signe fait foi, l'adresse de retour n'est pas une preuve.
class AchatsController < ApplicationController
  rate_limit to: 10, within: 3.minutes, only: :create

  def create
    pack = Pack.trouver(params[:pack])
    return head :not_found unless Paiement.actif? && pack
    unless params[:accepte] == "1"
      return redirect_to tableau_de_bord_path, alert: "Cochez la case des conditions de vente pour continuer."
    end

    session = Paiement.creer_session(
      compte: compte_connecte, pack: pack,
      succes: tableau_de_bord_url(paiement: "recu"), annulation: tableau_de_bord_url
    )
    redirect_to session.url, allow_other_host: true, status: :see_other
  rescue Stripe::StripeError => e
    Rails.logger.error("Stripe : #{e.class}")
    redirect_to tableau_de_bord_path, alert: "Le paiement est indisponible pour le moment. Rien n'a été débité."
  end
end
