class InscriptionsController < ApplicationController
  sans_connexion

  rate_limit to: 5, within: 1.hour, only: :create, with: -> { trop_d_inscriptions }

  def new
    @compte = Compte.new
  end

  def create
    @compte = Compte.new(parametres)
    if @compte.save
      # une premiere cle des l'inscription : sans elle, l'espace client est
      # une page vide et le nouveau venu ne sait pas quoi faire
      _cle, secret = Cle.emettre(compte: @compte, libelle: "Première clé")
      ouvrir_session(@compte)
      redirect_to tableau_de_bord_path,
                  flash: { cle_creee: secret, notice: "Compte créé. Voici votre première clé." }
    else
      render :new, status: :unprocessable_entity
    end
  end

  private

  def parametres = params.expect(compte: [ :email, :mot_de_passe ])

  def trop_d_inscriptions
    @compte = Compte.new
    flash.now[:alert] = "Trop d'inscriptions depuis votre adresse. Réessayez dans une heure."
    render :new, status: :too_many_requests
  end
end
