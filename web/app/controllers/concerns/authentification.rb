# Authentification web par cookie signe adosse a une Session en base.
# L'API n'utilise pas ce chemin : elle passe par une cle porteuse.
module Authentification
  extend ActiveSupport::Concern

  included do
    helper_method :compte_connecte, :connecte?
    before_action :exiger_connexion
  end

  class_methods do
    def sans_connexion(**options) = skip_before_action(:exiger_connexion, **options)
  end

  private

  def compte_connecte
    return @compte_connecte if defined?(@compte_connecte)

    @compte_connecte = session_courante&.compte
  end

  def session_courante
    jeton = cookies.signed[:session_noirci]
    @session_courante ||= Session.vivantes.find_by(jeton: jeton) if jeton.present?
  end

  def connecte? = compte_connecte.present?

  def exiger_connexion
    return if connecte?

    redirect_to connexion_path, alert: "Connectez-vous pour accéder à votre espace."
  end

  def ouvrir_session(compte)
    session = compte.sessions.create!(agent: request.user_agent.to_s.first(200),
                                      ip: request.remote_ip)
    cookies.signed.permanent[:session_noirci] = { value: session.jeton, httponly: true,
                                                  same_site: :lax }
  end

  def fermer_session
    session_courante&.destroy
    cookies.delete(:session_noirci)
  end
end
