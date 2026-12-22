module V1
  # POST /v1/restore : texte jetonisé -> texte restauré.
  #
  # Accepte soit une reference de dossier, soit la table renvoyee en mode
  # sans etat. La restauration tolere ce que font vraiment les modeles :
  # jetons en gras, ponctuation collee, casse changee.
  class RestaurationsController < BaseController
    def create
      return unless (texte = texte!)

      table = table_demandee
      return erreur(:not_found, "dossier inconnu ou expiré") unless table
      return unless facturer!(texte)

      rapport = Moteur.instance.restaurer(texte, table)
      render json: { texte: rapport[:text], restaures: rapport[:restored],
                     jetons_inconnus: rapport[:unknown],
                     jetons_inutilises: rapport[:unused], **solde }
    end

    def destroy
      coffre = @compte.coffres.find_by(reference: params[:dossier_id])
      return erreur(:not_found, "dossier inconnu") unless coffre

      coffre.destroy!
      head :no_content
    end

    private

    def table_demandee
      if params[:correspondances].respond_to?(:permit!)
        Noirci::Table.from_h(params[:correspondances].permit(tokens: {}, keys: {}, counts: {}).to_h)
      elsif params[:dossier_id].present?
        coffre = @compte.coffres.vivants.find_by(reference: params[:dossier_id])
        coffre && Noirci::Table.from_h(coffre.table)
      end
    end
  end
end
