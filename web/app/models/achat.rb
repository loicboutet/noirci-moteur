# Un paiement de credits confirme par Stripe. L'index unique sur la session
# Stripe rend le credit idempotent : Stripe rejoue ses webhooks.
class Achat < ApplicationRecord
  belongs_to :compte, optional: true

  validates :stripe_session_id, :pack, presence: true
  validates :mots, :centimes, numericality: { greater_than: 0 }

  # true si les mots ont ete credites, false si ce paiement etait deja connu
  def self.crediter!(stripe_session_id:, compte_id:, pack:)
    transaction(requires_new: true) do
      compte = Compte.find_by(id: compte_id)
      create!(stripe_session_id: stripe_session_id, compte: compte, pack: pack.cle,
              mots: pack.mots, centimes: pack.centimes)
      if compte
        compte.increment!(:credits_mots, pack.mots)
      else
        # compte supprime entre le paiement et la confirmation : a rembourser
        Rails.logger.error("Paiement #{stripe_session_id} sans compte : à rembourser")
      end
      true
    end
  rescue ActiveRecord::RecordNotUnique
    false
  end
end
