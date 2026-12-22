# Un compte client. L'authentification web passe par le mot de passe, l'API
# par des cles porteuses (modele Cle) : deux chemins, un seul compte.
class Compte < ApplicationRecord
  has_secure_password :mot_de_passe

  has_many :cles, dependent: :destroy
  has_many :sessions, dependent: :destroy
  has_many :coffres, dependent: :destroy
  has_many :consommations, dependent: :destroy
  # les achats sont des pieces comptables : ils survivent au compte, detaches
  has_many :achats, dependent: :nullify

  normalizes :email, with: ->(e) { e.to_s.strip.downcase }

  validates :email, presence: true, uniqueness: true,
                    format: { with: /\A[^@\s]+@[^@\s]+\.[^@\s]+\z/,
                              message: "n'a pas l'air d'une adresse valide" }
  validates :mot_de_passe, length: { minimum: 10 },
                           if: -> { mot_de_passe.present? }

  # Offert chaque mois, sans carte.
  OFFERT_PAR_MOIS = 20_000

  def mots_consommes_ce_mois
    consommations.where(created_at: Time.current.all_month).sum(:mots)
  end

  def offert_restant = [ OFFERT_PAR_MOIS - mots_consommes_ce_mois, 0 ].max

  def solde_total = offert_restant + credits_mots

  # Debite les mots demandes et les journalise, ou renvoie false si le solde
  # ne suffit pas. La verification se fait sous verrou : sans lui, deux
  # requetes simultanees lisent le meme solde et le depassent ensemble.
  #
  # On epuise d'abord l'offert du mois, ensuite les credits achetes : un
  # client qui a paye ne doit pas voir ses credits fondre tant qu'il reste
  # du gratuit.
  def consommer!(mots:, route:, cle: nil)
    with_lock do
      reste = [ mots - self.class.uncached { offert_restant }, 0 ].max
      next false if !actif? || reste > credits_mots

      update!(credits_mots: credits_mots - reste) if reste.positive?
      consommations.create!(mots: mots, route: route, cle: cle)
      true
    end
  end
end
