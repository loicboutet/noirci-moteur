# Page de telechargement. Les empreintes SHA-256 sont calculees a
# l'empaquetage et lues ici : un binaire qu'on distribue sans empreinte
# verifiable demande a l'utilisateur une confiance qu'il n'a aucun moyen de
# controler.
class TelechargementsController < ApplicationController
  sans_connexion

  MANIFESTE = Rails.root.join("config", "telechargements.json")

  def index
    @paquets = JSON.parse(MANIFESTE.read).transform_keys(&:to_sym)
  rescue Errno::ENOENT
    @paquets = {}
  end
end
