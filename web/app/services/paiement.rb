# Stripe Checkout, paiement unique. Actif seulement si les deux secrets sont
# poses (STRIPE_SECRET_KEY et STRIPE_WEBHOOK_SECRET, secrets GitHub transmis
# par Kamal) : sans eux, aucune page ne propose d'acheter quoi que ce soit.
class Paiement
  TVA = 20
  # version des conditions de vente acceptees, gardee avec le paiement
  CONDITIONS = "2026-12-22"

  class << self
    attr_writer :reglages

    def reglages = @reglages || { secret_key: ENV["STRIPE_SECRET_KEY"], webhook_secret: ENV["STRIPE_WEBHOOK_SECRET"] }

    def actif? = reglages[:secret_key].present? && reglages[:webhook_secret].present?

    def creer_session(compte:, pack:, succes:, annulation:)
      Stripe::Checkout::Session.create(
        { mode: "payment",
          client_reference_id: compte.id.to_s,
          customer_email: compte.email,
          metadata: { pack: pack.cle, conditions: CONDITIONS },
          # la facture part par mail ; il lui faut l'adresse et le numero de TVA
          customer_creation: "always",
          billing_address_collection: "required",
          tax_id_collection: { enabled: true },
          invoice_creation: { enabled: true },
          line_items: [ { quantity: 1, tax_rates: [ taux_tva ], price_data: {
            currency: "eur", unit_amount: pack.centimes,
            product_data: { name: "Noirci, #{pack.mots} mots" } } } ],
          success_url: succes, cancel_url: annulation },
        { api_key: reglages[:secret_key] }
      )
    end

    # Le taux est « inclus » : le client paie exactement le prix affiche.
    def taux_tva
      cle = { api_key: reglages[:secret_key] }
      connus = Stripe::TaxRate.list({ active: true, inclusive: true, limit: 100 }, cle).data
      taux = connus.find { |t| t.percentage == TVA && t.country == "FR" }
      taux ||= Stripe::TaxRate.create(
        { display_name: "TVA", percentage: TVA, inclusive: true, country: "FR" }, cle
      )
      taux.id
    end

    # leve Stripe::SignatureVerificationError si l'appel ne vient pas de Stripe
    def evenement(corps, signature)
      Stripe::Webhook.construct_event(corps, signature.to_s, reglages[:webhook_secret])
    end
  end
end
