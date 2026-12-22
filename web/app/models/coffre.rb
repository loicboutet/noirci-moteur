# La table de correspondance jeton vers valeur reelle.
#
# C'est la seule chose que le service conserve, et c'est deja beaucoup : ni
# le texte d'origine ni le texte masque ne sont ecrits. Le contenu est
# chiffre au repos et detruit a l'expiration.
#
# Le mode sans etat (l'API renvoie la table a l'appelant et n'ecrit rien)
# existe pour les clients qui ne veulent aucune retention du tout.
class Coffre < ApplicationRecord
  belongs_to :compte

  encrypts :charge

  validates :reference, presence: true, uniqueness: true

  scope :vivants, -> { where(expire_le: Time.current..) }
  scope :expires, -> { where(expire_le: ..Time.current) }

  DUREE_PAR_DEFAUT = 24.hours
  DUREE_MAX = 30.days

  def self.deposer(compte:, table:, duree: DUREE_PAR_DEFAUT)
    create!(compte: compte, reference: SecureRandom.uuid,
            charge: JSON.generate(table),
            expire_le: Time.current + [ duree, DUREE_MAX ].min)
  end

  def table = JSON.parse(charge)

  def self.purger = expires.destroy_all.size
end
