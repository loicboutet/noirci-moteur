class ClesController < ApplicationController
  def create
    _cle, secret = Cle.emettre(compte: compte_connecte,
                               libelle: params[:libelle].presence || "Clé sans nom")
    # le secret voyage par le flash (cookie chiffre), jamais par l'adresse :
    # elle finit dans l'historique, les journaux et l'en-tete Referer
    redirect_to tableau_de_bord_path,
                flash: { cle_creee: secret, notice: "Clé créée. Copiez-la, elle ne sera plus affichée." }
  end

  def destroy
    cle = compte_connecte.cles.vivantes.find(params[:id])
    cle.revoquer!
    redirect_to tableau_de_bord_path, notice: "Clé révoquée."
  end
end
