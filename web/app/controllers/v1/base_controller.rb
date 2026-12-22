module V1
  # API : authentification par cle porteuse, limite de debit, quota, journal
  # d'usage.
  class BaseController < ActionController::API
    APPELS_PAR_ADRESSE = 300
    APPELS_PAR_COMPTE = 120

    # par adresse avant toute chose : essayer des cles au hasard coute aussi
    rate_limit to: APPELS_PAR_ADRESSE, within: 1.minute, name: "adresse",
               with: -> { trop_d_appels }
    before_action :authentifier!
    rate_limit to: APPELS_PAR_COMPTE, within: 1.minute, name: "compte",
               by: -> { @compte.id }, with: -> { trop_d_appels }
    before_action :refuser_corps_illisible

    rescue_from ActionController::ParameterMissing do |e|
      erreur(:bad_request, "paramètre manquant : #{e.param}")
    end

    private

    def authentifier!
      secret = request.headers["Authorization"].to_s.delete_prefix("Bearer ").strip
      @cle = Cle.authentifier(secret)
      @compte = @cle&.compte
      return erreur(:unauthorized, "clé invalide ou révoquée") unless @compte&.actif?

      @cle.update_column(:derniere_utilisation, Time.current)
    end

    def trop_d_appels
      response.set_header("Retry-After", "60")
      erreur(:too_many_requests, "trop d'appels : réessayez dans une minute")
    end

    def refuser_corps_illisible
      erreur(:bad_request, "corps JSON illisible") if params[:_corps_illisible]
    end

    def facturer!(texte)
      @mots = Consommation.compter_mots(texte)
      return true if @compte.consommer!(mots: @mots, route: "#{request.method} #{request.path}", cle: @cle)

      erreur(:payment_required,
             "solde insuffisant : #{@mots} mots demandés, #{@compte.solde_total} disponibles")
      false
    end

    # Le texte a traiter, ou nil apres avoir repondu par une erreur.
    def texte!
      texte = params[:texte]
      raise ActionController::ParameterMissing, :texte unless texte.is_a?(String) && texte.valid_encoding? && texte.present?
      return texte if texte.length <= Moteur::TEXTE_MAX

      erreur(:content_too_large,
             "texte trop long : #{texte.length} caractères, la limite est de #{Moteur::TEXTE_MAX} par appel")
      nil
    end

    def solde = { mots_factures: @mots, solde_restant: @compte.reload.solde_total }

    def erreur(statut, message) = render(json: { erreur: message }, status: statut)
  end
end
