# Pages publiques : la landing, les mesures et les textes legaux.
class PagesController < ApplicationController
  sans_connexion

  def accueil; end

  # Les chiffres detailles vivent a part : ils rassurent l'acheteur
  # technique et encombrent tous les autres.
  def mesures; end

  def mentions_legales; end

  def confidentialite; end

  def conditions; end

  # n'existe que si l'on vend quelque chose
  def conditions_de_vente
    head :not_found unless Paiement.actif?
  end
end
