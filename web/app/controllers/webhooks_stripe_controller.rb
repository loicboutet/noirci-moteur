# Confirmation des paiements par Stripe. La signature est la seule
# authentification.
class WebhooksStripeController < ActionController::API
  PAIEMENTS = %w[checkout.session.completed checkout.session.async_payment_succeeded].freeze

  def create
    return head :not_found unless Paiement.branche?

    evenement = Paiement.evenement(request.raw_post, request.headers["Stripe-Signature"])
    crediter(evenement.data.object) if PAIEMENTS.include?(evenement.type)
    head :ok
  rescue Stripe::SignatureVerificationError, JSON::ParserError
    head :bad_request
  end

  private

  def crediter(session)
    return unless session.payment_status == "paid"

    pack = Pack.trouver(session.metadata["pack"])
    # montant inattendu ou pack inconnu : on echoue bruyamment, Stripe
    # rejouera, rien n'est credite de travers
    unless pack && session.amount_total == pack.centimes && session.currency == "eur"
      raise "paiement #{session.id} incohérent avec les packs"
    end

    Achat.crediter!(stripe_session_id: session.id, compte_id: session.client_reference_id, pack: pack)
  end
end
