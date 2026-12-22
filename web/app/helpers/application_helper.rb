module ApplicationHelper
  # Les chiffres mesures et les liens de publication (config/mesures.yml).
  def mesures = @mesures ||= lire_configuration("mesures.yml")

  def societe = @societe ||= lire_configuration("societe.yml")

  # Le site repond sous plusieurs adresses, une seule est donnee aux moteurs
  # de recherche et dans les exemples.
  def adresse_officielle = ENV["ADRESSE_OFFICIELLE"].presence || request.base_url

  # 20000 -> « 20 000 »
  def nombre(valeur) = number_with_delimiter(valeur, delimiter: " ")

  def euros(centimes) = number_to_currency(centimes / 100.0, unit: "€", separator: ",", delimiter: " ", format: "%n %u")

  private

  def lire_configuration(nom)
    ActiveSupport::OrderedOptions.new.merge!(
      YAML.safe_load_file(Rails.root.join("config", nom)).deep_symbolize_keys
    )
  end
end
