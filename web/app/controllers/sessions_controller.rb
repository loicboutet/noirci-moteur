class SessionsController < ApplicationController
  sans_connexion only: %i[new create]

  # par adresse d'ou viennent les essais, et par compte vise : l'un sans
  # l'autre laisse passer l'attaque repartie ou l'attaque en rafale
  rate_limit to: 10, within: 3.minutes, only: :create, name: "adresse",
             with: -> { trop_d_essais }
  rate_limit to: 10, within: 15.minutes, only: :create, name: "compte",
             by: -> { Digest::SHA256.hexdigest(params[:email].to_s.strip.downcase) },
             with: -> { trop_d_essais }

  def new; end

  def create
    compte = Compte.find_by(email: params[:email].to_s.strip.downcase)
    if compte&.authenticate_mot_de_passe(params[:mot_de_passe]) && compte.actif?
      ouvrir_session(compte)
      redirect_to tableau_de_bord_path
    else
      # message unique : distinguer « email inconnu » de « mot de passe
      # faux » renseigne un attaquant sur les comptes existants
      flash.now[:alert] = "Adresse ou mot de passe incorrect."
      render :new, status: :unprocessable_entity
    end
  end

  def destroy
    fermer_session
    redirect_to racine_path, notice: "À bientôt."
  end

  private

  def trop_d_essais
    flash.now[:alert] = "Trop d'essais de connexion. Réessayez dans quelques minutes."
    render :new, status: :too_many_requests
  end
end
