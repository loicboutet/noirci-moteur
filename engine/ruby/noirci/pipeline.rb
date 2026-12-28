# frozen_string_literal: true

require_relative "regles"
require_relative "regex_layer"
require_relative "gazetteer"
require_relative "propagation"
require_relative "vocabulaire"
require_relative "tools_filter"
require_relative "precision"
require_relative "anonymizer"

# Port exact du detecteur « noirci » de bench/detect/run.py, celui dont les
# chiffres sont publies : regex et sommes de controle, vocabulaire local,
# modele, communes, puis propagation sur tout le document.
#
# Chaque etage ne complete que ce que les precedents n'ont pas couvert : les
# spans qui chevauchent sont DECOUPES, jamais rejetes (sinon une personne
# accolee a une adresse disparait avec le span).
#
# L'engine/parite/ verifie la parite avec le Python et Rust.
module Noirci
  class Pipeline
    TYPES_MODELE = Regles::BRUT["noirci_types"].to_set.freeze
    CONFIRMATIONS = Regles::BRUT["noirci_confirme"]
                    .transform_values { |m| Regles.motif(m) }.freeze

    # Ponctuation de phrase, retiree au bord d'un morceau. Les autres symboles
    # restent : « + » d'un telephone, « $ » d'un mot de passe.
    BORDS = " \t\r\n\u00a0\u202f.,;:()[]{}«»\"'’“”".chars.to_set.freeze

    # model : objet repondant a #entities(text) ; nil = sans NER
    # vocabulaire : chemin d'un fichier ou tableau de lignes « valeur = TYPE »
    def initialize(model: nil, vocabulaire: nil)
      @model = model
      @vocabulaire = Vocabulaire.new(vocabulaire)
    end

    def detect(text)
      spans = RegexLayer.detect(text)
      occupied = Texte.occupation(spans)
      chars = text.chars

      # le vocabulaire local passe avant le modele : c'est une connaissance
      # certaine, elle doit ancrer la propagation plutot que la subir
      indices = @vocabulaire.detect(text) + ner_spans(text)
      sources = [indices, Gazetteer.detect_cities(text)]
      sources.each do |source|
        source.each do |s|
          clip(s, occupied, chars, text).each do |piece|
            Texte.occuper(occupied, piece[:start], piece[:end])
            spans << piece
          end
        end
      end

      # avant la propagation : « Avril » rendu a « Jean Avril » doit l'ancrer
      Precision.preciser(text, spans, indices)

      spans.concat(Propagation.persons(text, spans))
      spans.concat(Propagation.exact_mentions(text, spans))
      spans.concat(Propagation.enumerations(text, spans))
      spans.concat(Propagation.exact_mentions(text, spans))
      ToolsFilter.filtrer(Texte.trier(spans))
    end

    # texte -> [texte jetonise, table]
    def anonymize(text, table: nil, types: nil)
      Noirci.pseudonymize(text, detect(text), table: table, types: types)
    end

    private

    # ce qu'on garde du modele : ses types metier, et les types a format
    # seulement avec un indice minimal du format (NOIRCI_CONFIRM)
    def ner_spans(text)
      return [] unless @model

      @model.entities(text).filter_map do |e|
        type = e[:tag] || e[:type]
        value = e[:text] || e[:value]
        next unless TYPES_MODELE.include?(type) || CONFIRMATIONS[type]&.match?(value)
        # avant le decoupage : une fausse URL ne doit pas entamer le nom voisin
        next if ToolsFilter.invraisemblable?(type, value)

        { start: e[:start], end: e[:end], type: type, value: value }
      end
    end

    # decoupe un span autour des zones deja occupees
    def clip(span, occupied, chars, text)
      pieces = []
      start = nil
      (span[:start]..span[:end]).each do |i|
        free = i < span[:end] && !occupied[i]
        if free && start.nil?
          start = i
        elsif !free && start
          s = start
          s += 1 while s < i && BORDS.include?(chars[s])
          e = i
          e -= 1 while e > s && BORDS.include?(chars[e - 1])
          pieces << { start: s, end: e, type: span[:type], value: text[s...e] } if (s...e).any? { |k| Texte.alnum?(chars[k]) }
          start = nil
        end
      end
      pieces
    end
  end
end
