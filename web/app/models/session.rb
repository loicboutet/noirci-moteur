# Session web. Le jeton vit dans un cookie signe, la session en base : c'est
# ce qui permet a un client de fermer ses sessions a distance.
class Session < ApplicationRecord
  belongs_to :compte

  DUREE = 30.days

  before_validation on: :create do
    self.jeton ||= SecureRandom.urlsafe_base64(32)
  end

  validates :jeton, presence: true, uniqueness: true

  scope :vivantes, -> { where(created_at: DUREE.ago..) }

  # une session expiree ne sert plus, et elle porte une adresse IP
  def self.purger = where(created_at: ..DUREE.ago).delete_all
end
