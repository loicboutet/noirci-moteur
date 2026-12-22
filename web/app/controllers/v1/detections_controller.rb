module V1
  # POST /v1/detect : les spans seuls, rien n'est conservé.
  class DetectionsController < BaseController
    def create
      texte = texte!
      return unless texte && facturer!(texte)

      spans = Moteur.instance.detecter(texte)
      render json: {
        entites: spans.map { |s| { debut: s[:start], fin: s[:end], type: s[:type], valeur: s[:value] } },
        **solde
      }
    end
  end
end
