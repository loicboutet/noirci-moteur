# frozen_string_literal: true

require_relative "regles"

# Propagation document-entier. Port de bench/detect/propagation.py.
#
# 1. persons : les variantes de surface d'une personne deja detectee
#    ("DUPONT", "M. Dupont", "J. Dupont"). Jamais en minuscules : beaucoup de
#    patronymes francais sont des mots communs (Petit, Blanc, Roy).
# 2. exact_mentions : toute autre mention d'une societe, ville ou adresse deja
#    detectee, casse et accents replies (« VERDALIS » en signature).
# 3. enumerations : dans une liste, les voisins d'une societe connue en sont.
module Noirci
  module Propagation
    TITLES = Regles::BRUT["titres"]
    TITRE_SEUL = Regles.compiler("\\A#{TITLES}\\z")
    LISTE = Regles.motif(Regles::BRUT["liste"])
    SEPARATEUR = Regles.motif(Regles::BRUT["separateur"])
    MOTS_LISTE = Regles::BRUT["mots_liste"].to_set.freeze
    EXACT_TYPES = Regles::BRUT["types_repetes"].freeze
    ENUM_TYPES = Regles::BRUT["types_enumeration"].freeze

    module_function

    def name_parts(value)
      tokens = value.split(/\p{Space}+/).reject(&:empty?)
                    .reject { |t| t.match?(TITRE_SEUL) }
                    .select { |t| t.match?(/\A[\p{L}\p{Nl}\p{No}]/) }
      return [nil, nil] if tokens.empty?
      return [nil, tokens.first] if tokens.length == 1

      [tokens.first, tokens.last]
    end

    def variant_source(first, last)
      nu = Texte.sans_accents(last)
      lasts = [last, last.upcase, nu, nu.upcase].map { |f| Regexp.escape(f) }
                                                .uniq.sort_by { |f| -f.length }.join("|")
      initial = ""
      if first
        firsts = [first, first.upcase].map { |f| Regexp.escape(f) }
                                      .uniq.sort_by { |f| -f.length }.join("|")
        initial = "(?:(?:#{firsts})\\s+|#{Regexp.escape(first[0].upcase)}\\.\\s*)?"
      end
      "(?:#{TITLES}\\s+)?#{initial}(?:#{lasts})\\b"
    end

    def persons(text, spans)
      people = spans.select { |s| s[:type] == "PERSON" }
      return [] if people.empty?

      occupied = Texte.occupation(spans)
      extra = []
      seen = {}
      people.each do |p|
        first, last = name_parts(p[:value])
        next if last.nil? || last.length < 3

        source = variant_source(first, last)
        next if seen[source]

        seen[source] = true
        Texte.chaque(Regles.compiler(source), text) do |m|
          debut, fin = m.begin(0), m.end(0)
          next unless Texte.libre?(occupied, debut, fin)

          Texte.occuper(occupied, debut, fin)
          extra << { start: debut, end: fin, type: "PERSON", value: m[0] }
        end
      end
      extra
    end

    def exact_mentions(text, spans, types: EXACT_TYPES)
      occupied = Texte.occupation(spans)

      values = {}
      spans.each do |s|
        v = s[:value].strip
        next unless types.include?(s[:type]) && v.length >= 4 && !v.match?(/\A[\p{Nd}\p{No}]+\z/)

        values[v] ||= s[:type]
      end
      return [] if values.empty?

      folded = Texte.plier(text)
      extra = []
      values.each do |value, etype|
        needle = Texte.plier(value)
        pos = 0
        while (i = folded.index(needle, pos))
          pos = i + 1
          stop = i + value.length
          next unless Texte.libre?(occupied, i, stop)
          next if i.positive? && Texte.alnum?(text[i - 1])
          next if stop < text.length && Texte.alnum?(text[stop])

          surface = text[i...stop]
          next if surface != value && !Texte.majuscule?(surface)

          Texte.occuper(occupied, i, stop)
          extra << { start: i, end: stop, type: etype, value: surface }
        end
      end
      extra
    end

    def mot_commun?(part)
      base = Texte.sans_accents(part).downcase.gsub(/\A[.,;:!?)]+|[.,;:!?)]+\z/, "")
      MOTS_LISTE.include?(base)
    end

    # Dans une liste d'au moins trois elements capitalises, si l'un est deja
    # une societe, les autres le sont aussi. Un element deja type autrement
    # bloque toute la liste.
    def enumerations(text, spans, types: ENUM_TYPES)
      return [] unless spans.any? { |s| types.include?(s[:type]) }

      par_pos = {}
      spans.each { |s| (s[:start]...s[:end]).each { |k| par_pos[k] = s[:type] } }

      extra = []
      Texte.chaque(LISTE, text) do |m|
        items = []
        pos = m.begin(0)
        m[0].split(SEPARATEUR, -1).each do |part|
          i = text.index(part, pos)
          next unless i

          items << [i, i + part.length, part]
          pos = i + part.length
        end
        next if items.length < 3

        vus = items.flat_map { |i, j, _| (i...j).map { |k| par_pos[k] } }.uniq.compact
        ancres = vus & types
        next if ancres.empty? || !(vus - types).empty?

        etype = ancres.min
        items.each do |i, j, part|
          next if (i...j).any? { |k| par_pos[k] }
          next if part.length < 3 || mot_commun?(part)

          (i...j).each { |k| par_pos[k] = etype }
          extra << { start: i, end: j, type: etype, value: part }
        end
      end
      extra
    end
  end
end
