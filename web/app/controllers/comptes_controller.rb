# Suppression de son compte par l'utilisateur. Le mot de passe est redemande :
# une session laissee ouverte ne doit pas suffire a tout effacer.
class ComptesController < ApplicationController
  rate_limit to: 10, within: 3.minutes, only: :destroy,
             with: -> { redirect_to tableau_de_bord_path, alert: "Trop d'essais. Réessayez dans quelques minutes." }

  def destroy
    unless compte_connecte.authenticate_mot_de_passe(params[:mot_de_passe].to_s)
      return redirect_to tableau_de_bord_path, alert: "Mot de passe incorrect, rien n'a été supprimé."
    end

    compte_connecte.destroy!
    cookies.delete(:session_noirci)
    redirect_to racine_path, notice: "Votre compte, vos clés et vos tables de correspondance sont supprimés.",
                             status: :see_other
  end
end
