# Cle d'API. On ne stocke jamais la valeur en clair, seulement son empreinte
# SHA-256 et son prefixe, pour que le client reconnaisse ses cles dans la
# liste sans qu'on ait a les conserver.
class Cle < ApplicationRecord
  belongs_to :compte
  has_many :consommations, dependent: :nullify

  validates :libelle, presence: true
  validates :empreinte, presence: true, uniqueness: true

  scope :vivantes, -> { where(revoquee_le: nil) }

  def self.emettre(compte:, libelle: "Cle par defaut")
    secret = "nrc_#{SecureRandom.alphanumeric(40)}"
    cle = create!(compte: compte, libelle: libelle,
                  empreinte: empreinte_de(secret), prefixe: secret[0, 12])
    [ cle, secret ] # le secret n'existe qu'ici, une seule fois
  end

  def self.empreinte_de(secret) = Digest::SHA256.hexdigest(secret)

  def self.authentifier(secret)
    return nil if secret.blank?

    vivantes.includes(:compte).find_by(empreinte: empreinte_de(secret))
  end

  def revoquer! = update!(revoquee_le: Time.current)
  def revoquee? = revoquee_le.present?
  def apercu = "#{prefixe}#{'•' * 12}"
end
