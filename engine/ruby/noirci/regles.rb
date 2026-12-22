# frozen_string_literal: true

require "json"
require "set"

# Regles exportees de la reference Python (engine/parite/generer_regles.py) et
# outils pour les appliquer avec la MEME semantique.
#
# Le piege : en Ruby, \w, \d et \s ne couvrent que l'ASCII. « Hélène » n'est
# pas un mot pour \w, et l'espace insecable, partout en francais, n'est pas
# un blanc pour \s. Les motifs Python sont donc traduits, jamais recopies.
module Noirci
  module Regles
    DONNEES = File.expand_path("../../../data", __dir__)
    BRUT = JSON.parse(File.read(File.join(__dir__, "regles.json"), encoding: "utf-8")).freeze
    # nom du dossier du modele, sous models/
    DOSSIER_MODELE = ENV.fetch("NOIRCI_MODELE_NOM", BRUT["dossier_modele"])

    MOT = '\p{L}\p{N}_'

    # Onigmo perd la minuscule de la premiere lettre d'une plage accentuee
    # sous /i (« à » ne correspond pas a [À-Þ]) : on les nomme.
    PLAGES = { "À-Þ" => "À-Þà-öø-þ", "À-Ö" => "À-Öà-ö", "Ø-Þ" => "Ø-Þø-þ" }.freeze

    module_function

    # source d'un motif Python -> source Onigmo equivalente
    def traduire(source)
      source = source.gsub('[^\W\d_]', '[\p{L}\p{Nl}\p{No}]')
      sortie = +""
      classe = false
      debut_classe = false
      i = 0
      while i < source.length
        c = source[i]
        if c == "\\"
          d = source[i + 1]
          sortie << case d
                    when "w" then classe ? MOT : "[#{MOT}]"
                    when "d" then '\p{Nd}'
                    when "D" then '\P{Nd}'
                    when "s" then '\p{Space}'
                    when "S" then '\P{Space}'
                    when "W" then classe ? raise(ArgumentError, "\\W dans une classe") : "[^#{MOT}]"
                    else "\\#{d}"
                    end
          i += 2
          debut_classe = false
          next
        end
        if classe
          if c == "]" && !debut_classe
            classe = false
            sortie << c
          elsif c == "["
            sortie << '\['
          else
            sortie << c
          end
          debut_classe = false
        elsif c == "["
          classe = true
          debut_classe = true
          sortie << c
          if source[i + 1] == "^"
            sortie << "^"
            i += 1
          end
        elsif c == "$"
          sortie << '(?=\n?\z)'
        elsif c == "^"
          sortie << '\A'
        else
          sortie << c
        end
        i += 1
      end
      sortie
    end

    def compiler(source, insensible: false)
      traduit = traduire(source)
      traduit = traduit.gsub(Regexp.union(PLAGES.keys), PLAGES) if insensible
      Regexp.new(traduit, insensible ? Regexp::IGNORECASE : 0)
    end

    # entree {"m" => source, "i" => bool} du fichier de regles
    def motif(entree) = compiler(entree["m"], insensible: entree["i"])
  end

  # Equivalents des methodes de chaine Python dont la detection depend.
  module Texte
    ALNUM = /[\p{L}\p{N}]/
    MARQUES = /\p{Mn}/

    @plis = {}

    class << self
      def alnum?(car) = !car.nil? && car.match?(ALNUM)

      def sans_accents(chaine) = chaine.unicode_normalize(:nfd).gsub(MARQUES, "")

      # repli casse + accents a longueur constante (offsets preserves)
      def plier(chaine)
        chaine.each_char.map { |c| @plis[c] ||= (sans_accents(c)[0] || c).downcase[0] }.join
      end

      def majuscule?(chaine) = chaine.match?(/[\p{Lu}\p{Lt}]/)

      # positions -> occupees
      def occupation(spans)
        pris = {}
        spans.each { |s| (s[:start]...s[:end]).each { |i| pris[i] = true } }
        pris
      end

      def libre?(pris, debut, fin) = (debut...fin).none? { |i| pris[i] }

      def occuper(pris, debut, fin) = (debut...fin).each { |i| pris[i] = true }

      # tri stable par position, comme sorted() en Python
      def trier(spans) = spans.each_with_index.sort_by { |s, i| [s[:start], i] }.map(&:first)

      def chaque(motif, texte)
        texte.scan(motif) { yield Regexp.last_match }
      end
    end
  end
end
