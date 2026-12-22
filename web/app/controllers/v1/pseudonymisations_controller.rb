module V1
  # POST /v1/anonymize
  #
  # Deux modes. Par defaut la table de correspondance est deposee chez nous,
  # chiffree et bornee dans le temps, et on renvoie une reference. En mode
  # sans etat (sans_etat=1) elle est renvoyee a l'appelant et RIEN n'est
  # ecrit : c'est pour les clients qui refusent toute retention.
  class PseudonymisationsController < BaseController
    def create
      texte = texte!
      return unless texte && facturer!(texte)

      # une liste en JSON, ou « PERSON,EMAIL » en formulaire
      types = Array(params[:types]).flat_map { |t| t.to_s.split(",") }.presence
      masque, table = Moteur.instance.pseudonymiser(texte, types: types)
      base = { texte: masque, entites: table.tokens.size, **solde }

      render status: :created, json: base.merge(
        sans_etat? ? { correspondances: table.to_h } : depot(table)
      )
    end

    private

    # « 0 » et « false » veulent dire non, y compris en formulaire
    def sans_etat? = ActiveModel::Type::Boolean.new.cast(params[:sans_etat].presence)

    def depot(table)
      heures = params[:duree_heures].to_s.to_i
      duree = heures.positive? ? heures.hours : Coffre::DUREE_PAR_DEFAUT
      coffre = Coffre.deposer(compte: @compte, table: table.to_h, duree: duree)
      { dossier_id: coffre.reference, expire_le: coffre.expire_le.iso8601 }
    end
  end
end
