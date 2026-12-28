# frozen_string_literal: true

require_relative "regles"
require_relative "tools_filter"

# Le vrai type des dates et des montants, port de bench/detect/precision.py.
# Ils restent en clair par defaut (TYPES_EN_CLAIR) : une date de naissance ou
# « Jean Avril » ne doivent donc pas garder le type DATE des motifs.
module Noirci
  module Precision
    TYPES_EN_CLAIR = Regles::BRUT["types_en_clair"].to_set.freeze
    NAISSANCE = Regles.motif(Regles::BRUT["naissance"])
    FENETRE = Regles::BRUT["naissance_fenetre"]
    VOIE = Regles.motif(Regles::BRUT["voie"])
    NUMERO = Regles.motif(Regles::BRUT["numero"])

    module_function

    # indices : le vocabulaire local et le modele, avant decoupage
    def preciser(text, spans, indices)
      corriges = {}
      spans.each do |s|
        next unless TYPES_EN_CLAIR.include?(s[:type]) && (type = type_precis(text, s, indices))

        s[:type] = type
        corriges[s[:value]] ||= type
      end
      # la meme valeur ailleurs dans le document est la meme donnee
      spans.each { |s| s[:type] = corriges[s[:value]] || s[:type] if TYPES_EN_CLAIR.include?(s[:type]) }
    end

    def type_precis(text, span, indices)
      indices.each do |i|
        next if TYPES_EN_CLAIR.include?(i[:type])

        if i[:type] == "DATE_BIRTH"
          return "DATE_BIRTH" if span[:type] == "DATE" && i[:start] < span[:end] && span[:start] < i[:end]
        elsif i[:start] <= span[:start] && span[:end] <= i[:end]
          # un type que le filtre final rejetterait ferait perdre le span
          return i[:type] if ToolsFilter.filtrer([span.merge(type: i[:type])]).any?
        end
      end
      return "REF" if span[:type] == "AMOUNT" && span[:value].match?(NUMERO)

      return unless span[:type] == "DATE"

      avant = text[[0, span[:start] - FENETRE].max...span[:start]]
      return "DATE_BIRTH" if avant.match?(NAISSANCE)

      "ADDRESS" if avant.match?(VOIE)
    end
  end
end
