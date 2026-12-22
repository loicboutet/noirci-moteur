# Noirci::Model — cerveau NER francais duck-type pour top_secret (thoughtbot).
#
# top_secret injecte le modele via `TopSecret::Text.new(input, model:)` et
# attend l'interface de Mitie::NER : `entities(text) -> [{text:, tag:,
# score:}]`. Cette classe la fournit, servie par NOS exports ONNX int8
# (camembert-ner generique pour PERSON/LOC + Anonym-IA pour le reste) via
# les gems ankane onnxruntime + tokenizers. Zero Python, zero MITIE.
#
# POC phase 4 — le pipeline complet (regex+checksums, gazetteer,
# propagation) sera porte dans le service Rails ; ici on branche la couche
# NER pour prouver l'interoperabilite top_secret.

require "onnxruntime"
require "tokenizers"
require "json"

module Noirci
  class NerEngine
    def initialize(dir, label_map)
      @tokenizer = Tokenizers.from_file(File.join(dir, "tokenizer.json"))
      config = JSON.parse(File.read(File.join(dir, "config.json")))
      @id2label = config["id2label"]
      @model = OnnxRuntime::Model.new(File.join(dir, "model_int8.onnx"))
      @bos = @tokenizer.token_to_id("<s>")
      @eos = @tokenizer.token_to_id("</s>")
      @label_map = label_map
    end

    # -> [{text:, tag:, score:, start:, end:}]
    def entities(text)
      enc = @tokenizer.encode(text, add_special_tokens: false)
      return [] if enc.ids.empty?

      ids = [@bos] + enc.ids + [@eos]
      logits = @model.predict({
        "input_ids" => [ids],
        "attention_mask" => [Array.new(ids.size, 1)]
      })["logits"][0]

      spans = []
      cur = nil
      enc.offsets.each_with_index do |(s, e), i|
        row = logits[i + 1]
        # softmax du meilleur logit pour un score comparable a MITIE
        max_idx = row.each_with_index.max[1]
        exp = row.map { |v| Math.exp(v - row[max_idx]) }
        score = 1.0 / exp.sum
        label = @id2label[max_idx.to_s]

        if label == "O" || s == e
          cur = nil
          next
        end
        prefix, raw = label.split("-", 2)
        tag = @label_map[raw]
        if tag.nil?  # label hors perimetre de ce moteur
          cur = nil
          next
        end

        if cur && cur[:tag] == tag && prefix == "I"
          cur[:end] = e
          cur[:scores] << score
        else
          cur = { start: s, end: e, tag: tag, scores: [score] }
          spans << cur
        end
      end

      spans.map do |sp|
        s, e = snap_word_boundaries(text, sp[:start], sp[:end])
        { text: text[s...e], tag: sp[:tag],
          score: sp[:scores].sum / sp[:scores].size, start: s, end: e }
      end
    end

    private

    # meme regle que le pipeline Python : un nom a moitie masque est une fuite
    def snap_word_boundaries(text, s, e)
      s += 1 while s < e && text[s] == " "
      s -= 1 while s > 0 && text[s] =~ /[[:alnum:]]/ && text[s - 1] =~ /[[:alnum:]]/
      e += 1 while e < text.size && text[e - 1] =~ /[[:alnum:]]/ && text[e] =~ /[[:alnum:]]/
      [s, e]
    end
  end

  # Interface Mitie::NER attendue par top_secret : entities(text).
  # Fusionne camembert-ner generique (PERSON/LOCATION, meilleur rappel
  # mesure) et Anonym-IA (ORGANIZATION et types PII), priorite au premier.
  class Model
    GENERIC_MAP = { "PER" => "PERSON", "LOC" => "LOCATION", "ORG" => "ORGANIZATION" }.freeze
    PII_MAP = {
      "NOM_SOCIETE" => "ORGANIZATION",
      "NOM_PERSONNE" => "PERSON", "PRENOM_PERSONNE" => "PERSON",
      "VILLE" => "LOCATION", "NOM_VOIE" => "LOCATION", "NUMERO_VOIE" => "LOCATION",
      "CODE_POSTAL" => "LOCATION",
    }.freeze

    # top_secret appelle model.doc(text) puis doc.entities (API Mitie::NER)
    Doc = Struct.new(:model, :text) do
      def entities
        @entities ||= model.entities(text)
      end
    end

    def initialize(models_dir = "models")
      @generic = NerEngine.new(File.join(models_dir, "camembert-ner"), GENERIC_MAP)
      @pii = NerEngine.new(File.join(models_dir, "camembert-pii"), PII_MAP)
    end

    def doc(text)
      Doc.new(self, text)
    end

    def entities(text)
      primary = @generic.entities(text)
      taken = primary.flat_map { |e| (e[:start]...e[:end]).to_a }.to_set
      extra = @pii.entities(text).reject do |e|
        (e[:start]...e[:end]).any? { |i| taken.include?(i) }
      end
      (primary + extra).sort_by { |e| e[:start] }
    end
  end
end
