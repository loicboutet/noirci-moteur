# frozen_string_literal: true

require_relative "checksums"
require_relative "regles"

# Couche A : detection deterministe (regex + checksums + formats).
# Port de bench/detect/regex_layer.py — parite garantie par le harness.
#
# Regles : les patterns AVEC checksum decident seuls ; les formats forts
# (email, URL, plaque SIV, MAC, IPv6) aussi ; les patterns faibles exigent un
# mot de contexte avant. Pre-normalisation OCR + passe "sauts de ligne
# aplatis" pour les valeurs coupees dans un PDF.
module Noirci
  module RegexLayer
    CONTEXT_WINDOW = Regles::BRUT["fenetre_contexte"]

    Pattern = Struct.new(:type, :regex, :context, keyword_init: true)

    # les motifs viennent de bench/detect/regex_layer.py, dans leur ordre de
    # declaration : a longueur egale c'est lui qui fixe la priorite
    PATTERNS = Regles::BRUT["motifs"].map do |m|
      Pattern.new(type: m["type"], regex: Regles.motif(m),
                  context: m["contexte"] && Regles.compiler(m["contexte"], insensible: true))
    end.freeze

    VALIDATORS = {
      "IBAN" => ->(v) { Checksums.iban_valid?(v) },
      "NIR" => ->(v) { Checksums.nir_valid?(v) },
      "SIRET" => ->(v) { Checksums.siret_valid?(v.delete(" ")) },
      "TVA" => ->(v) { Checksums.tva_fr_valid?(v) },
      "SIREN" => ->(v) { Checksums.siren_valid?(v.delete(" ")) },
      "CARD" => ->(v) { Checksums.luhn_valid?(v.delete(" ")) },
      "IP" => ->(v) { Checksums.ip_valid?(v) },
    }.freeze

    FLATTEN_EXCLUDE = %w[ADDRESS COMPANY CITY URL REF USERAGENT SECRET AGE].freeze
    TO_DIGIT = { "O" => "0", "o" => "0", "l" => "1", "I" => "1", "S" => "5",
                 "s" => "5", "B" => "8", "b" => "8" }.freeze
    TO_LETTER = { "0" => "o", "1" => "l", "5" => "s", "8" => "b" }.freeze

    module_function

    # Corrige les confusions OCR token par token, longueur conservee.
    def ocr_normalize(text)
      text.gsub(/[A-Za-z0-9]+/) do |tok|
        next tok if tok.length < 2

        digits = tok.count("0-9")
        map = digits * 2 >= tok.length ? TO_DIGIT : TO_LETTER
        tok.chars.map { |c| map[c] || c }.join
      end
    end

    def detect(text)
      variants = [text]
      [text, ocr_normalize(text)].each do |base|
        [base, base.tr("\n", " ")].each { |v| variants << v unless variants.include?(v) }
      end

      candidates = scan(text, text)
      seen = candidates.map { |c| [c[:start], c[:end], c[:type]] }.to_set
      variants.drop(1).each do |variant|
        flattened = text.include?("\n") && !variant.include?("\n")
        scan(variant, text).each do |c|
          next if flattened && FLATTEN_EXCLUDE.include?(c[:type])

          key = [c[:start], c[:end], c[:type]]
          next if seen.include?(key)

          seen << key
          candidates << c
        end
      end
      resolve(candidates)
    end

    def scan(text, original)
      out = []
      PATTERNS.each do |p|
        text.to_enum(:scan, p.regex).each do
          m = Regexp.last_match
          # si le pattern a un groupe, le span est le groupe 1 (le mot-cle
          # declencheur reste en clair)
          idx = m.captures.empty? ? 0 : 1
          value = m[idx]
          next if value.nil? || value.empty?
          next if VALIDATORS.key?(p.type) && !VALIDATORS[p.type].call(value)

          if p.context
            # la fenetre precede le debut de TOUT le motif, pas du groupe
            before = text[[0, m.begin(0) - CONTEXT_WINDOW].max...m.begin(0)]
            next unless before.match?(p.context)
          end
          out << { start: m.begin(idx), end: m.end(idx), type: p.type,
                   value: original[m.begin(idx)...m.end(idx)] }
        end
      end
      out
    end

    # le span le plus long gagne ; a longueur egale, premier arrive
    def resolve(candidates)
      sorted = candidates.each_with_index
                         .sort_by { |c, i| [c[:start] - c[:end], c[:start], i] }
                         .map(&:first)
      kept = []
      occupied = {}
      sorted.each do |c|
        next unless Texte.libre?(occupied, c[:start], c[:end])

        Texte.occuper(occupied, c[:start], c[:end])
        kept << c
      end
      kept.sort_by { |c| c[:start] }
    end
  end
end
