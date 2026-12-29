class ApplicationController < ActionController::Base
  include Authentification

  allow_browser versions: :modern

  helper_method :vente_proposee?

  private

  def vente_proposee? = Paiement.propose_a?(compte_connecte)
end
