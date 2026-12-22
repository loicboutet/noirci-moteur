# frozen_string_literal: true

require "onnxruntime"
require "tokenizers"
require "json"
require "set"
require_relative "regles"

# Couche NER : notre fine-tune CamemBERT exporte en ONNX int8, servi par les
# gems ankane. Port de bench/detect/ner_onnx.py.
#
# Deux details qui ne sont pas des details :
#
# 1. FENETRAGE. Le tokenizer.json sauve apres un entrainement embarque une
#    troncature silencieuse. Sans fenetrage, la fin de tout document long
#    n'est jamais analysee : les signatures d'email, donc les noms et les
#    telephones, passaient en clair. Ce bug est reste invisible sur tous les
#    benchmarks synthetiques (segments courts) et n'est apparu que sur de
#    vrais emails.
#
# 2. RECALAGE SUR LES MOTS. Le modele coupe parfois en plein sous-token
#    (« Arthur Sam|son »). Un nom a moitie masque est une fuite, pas un
#    demi-succes : on etend le span jusqu'aux frontieres de mot.
module Noirci
  class Ner
    FENETRE = Regles::BRUT["fenetre_modele"]     # tokens utiles par passe
    RECOUVREMENT = Regles::BRUT["recouvrement"]  # marge, moities jetees
    JOINTURES = Regles::BRUT["jointures"].chars.to_set.freeze
    CASSE_SUSPECTE = Regles.motif(Regles::BRUT["casse_suspecte"])

    # Les labels du modele portent deja nos types ; le mapping reste ouvert
    # pour brancher un modele tiers sans toucher au reste.
    # threads : fils d'inference (nil = choix d'ONNX Runtime)
    def initialize(dir, label_map: {}, threads: nil)
      @tokenizer = Tokenizers.from_file(File.join(dir, "tokenizer.json"))
      @tokenizer.no_truncation if @tokenizer.respond_to?(:no_truncation)
      @tokenizer.no_padding if @tokenizer.respond_to?(:no_padding)
      config = JSON.parse(File.read(File.join(dir, "config.json")))
      @id2label = config["id2label"]
      options = threads ? { intra_op_num_threads: threads } : {}
      @model = OnnxRuntime::Model.new(File.join(dir, "model_int8.onnx"), **options)
      @bos = @tokenizer.token_to_id("<s>")
      @eos = @tokenizer.token_to_id("</s>")
      @label_map = label_map
    end

    # Premiere passe sur le texte, puis seconde sur le texte a casse reparee
    # (bruit OCR) : ses spans ne completent que les trous.
    def detect(text)
      spans = detect_raw(text)
      repare = repare_casse(text)
      return spans if repare == text

      occupe = Texte.occupation(spans)
      detect_raw(repare).each do |s|
        next unless Texte.libre?(occupe, s[:start], s[:end])

        Texte.occuper(occupe, s[:start], s[:end])
        spans << s.merge(value: text[s[:start]...s[:end]])
      end
      Texte.trier(spans)
    end

    def detect_raw(text)
      enc = @tokenizer.encode(text, add_special_tokens: false)
      ids = enc.ids
      return [] if ids.empty?

      labels = etiquettes(ids)
      chars = text.chars
      spans = decode_bio(text, enc.offsets, labels)
      recale(chars, spans)
      fusionne(chars, spans).map do |s|
        { start: s[0], end: s[1], type: s[2], value: text[s[0]...s[1]] }
      end
    end

    # « ArtHur », « MARÉChAL » -> « Arthur », « Maréchal », longueur conservee
    def repare_casse(text)
      text.gsub(CASSE_SUSPECTE) do |tok|
        next tok if tok.length < 3 || minuscules?(tok) || capitales?(tok) || titre?(tok)

        repare = tok[0].upcase + tok[1..].downcase
        repare.length == tok.length ? repare : tok
      end
    end

    # Interface Mitie::NER attendue par la gem top_secret (thoughtbot).
    Doc = Struct.new(:moteur, :text) do
      def entities
        @entities ||= moteur.detect(text).map do |s|
          { text: s[:value], tag: s[:type], score: 1.0,
            start: s[:start], end: s[:end] }
        end
      end
    end

    def doc(text) = Doc.new(self, text)
    def entities(text) = doc(text).entities

    private

    # (debut, fin, garde_de, garde_a) : on ne conserve d'une fenetre que sa
    # partie centrale, les bords etant mal contextualises.
    def fenetres(n)
      pas = FENETRE - RECOUVREMENT
      out = []
      debut = 0
      loop do
        fin = [debut + FENETRE, n].min
        out << [debut,
                fin,
                debut.zero? ? debut : debut + RECOUVREMENT / 2,
                fin == n ? fin : fin - RECOUVREMENT / 2]
        break if fin == n

        debut += pas
      end
      out
    end

    def etiquettes(ids)
      labels = Array.new(ids.size)
      fenetres(ids.size).each do |debut, fin, garde_de, garde_a|
        chunk = [@bos] + ids[debut...fin] + [@eos]
        logits = @model.predict({
          "input_ids" => [chunk],
          "attention_mask" => [Array.new(chunk.size, 1)]
        })["logits"][0]
        (garde_de...garde_a).each do |i|
          ligne = logits[i - debut + 1]
          labels[i] = @id2label[ligne.each_with_index.max[1].to_s]
        end
      end
      labels
    end

    def decode_bio(_text, offsets, labels)
      spans = []
      cur = nil
      offsets.each_with_index do |(s, e), i|
        label = labels[i]
        if label.nil? || label == "O" || s == e
          cur = nil
          next
        end
        prefix, _, brut = label.partition("-")
        type = @label_map.fetch(brut, brut)
        if cur && cur[2] == type && prefix == "I"
          cur[1] = e
        else
          cur = [s, e, type]
          spans << cur
        end
      end
      spans
    end

    def recale(chars, spans)
      spans.each do |s|
        s[0] -= 1 while s[0].positive? && Texte.alnum?(chars[s[0]]) && Texte.alnum?(chars[s[0] - 1])
        s[1] += 1 while s[1] < chars.size && Texte.alnum?(chars[s[1] - 1]) && Texte.alnum?(chars[s[1]])
        # « +41 21… » : le signe fait partie du numero
        s[0] -= 1 if s[2] == "PHONE" && s[0].positive? && chars[s[0] - 1] == "+"
      end
    end

    # « Marie » + « Ferrand » separes par une espace forment une seule
    # personne ; un montant et sa devise, un seul montant. Deux spans de meme
    # type qui se chevauchent apres recalage fusionnent aussi.
    def fusionne(chars, spans)
      out = []
      spans.each do |s|
        prec = out.last
        entre = prec && prec[1] < s[0] ? chars[prec[1]...s[0]] : []
        if prec && prec[2] == s[2] && entre.all? { |c| JOINTURES.include?(c) }
          prec[1] = [prec[1], s[1]].max
        else
          out << s
        end
      end
      out
    end

    # equivalents de str.islower, isupper et istitle
    def minuscules?(tok) = tok.match?(/\p{Ll}/) && !tok.match?(/[\p{Lu}\p{Lt}]/)

    def capitales?(tok) = tok.match?(/\p{Lu}/) && !tok.match?(/[\p{Ll}\p{Lt}]/)

    def titre?(tok)
      precede = vu = false
      tok.each_char do |c|
        if c.match?(/[\p{Lu}\p{Lt}]/)
          return false if precede

          precede = vu = true
        elsif c.match?(/\p{Ll}/)
          return false unless precede

          vu = true
        else
          precede = false
        end
      end
      vu
    end
  end
end
