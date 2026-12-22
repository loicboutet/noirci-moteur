# Journal d'usage. On enregistre un nombre de mots et une route, jamais un
# contenu.
class Consommation < ApplicationRecord
  belongs_to :compte
  belongs_to :cle, optional: true

  validates :route, presence: true
  validates :mots, numericality: { greater_than_or_equal_to: 0 }

  def self.compter_mots(texte) = texte.to_s.scan(/\S+/).size
end
