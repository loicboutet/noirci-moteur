# frozen_string_literal: true

require_relative "regles"

# Vocabulaire propre au deploiement : les noms que seul l'utilisateur connait
# (sa raison sociale, ses clients, ses projets), une entree par ligne au
# format « valeur = TYPE », type facultatif (COMPANY par defaut).
# Port de bench/detect/vocabulaire.py.
module Noirci
  class Vocabulaire
    APRES_MONTANT = Regles.motif(Regles::BRUT["apres_montant"])

    # source : chemin d'un fichier, tableau de lignes, ou nil (vocabulaire vide)
    def initialize(source = nil)
      lignes = case source
               when nil then []
               when Array then source
               else File.readlines(source, encoding: "utf-8")
               end
      @entrees = lignes.filter_map { |l| entree(l) }
                       .each_with_index.sort_by { |e, i| [-e[0].length, i] }.map(&:first)
    end

    def detect(text)
      return [] if @entrees.empty?

      replie = Texte.plier(text)
      pris = {}
      spans = []
      @entrees.each do |aiguille, type, origine|
        exige_maj = Texte.majuscule?(origine)
        depart = 0
        while (i = replie.index(aiguille, depart))
          depart = i + 1
          j = i + aiguille.length
          next unless Texte.libre?(pris, i, j)
          next if i.positive? && (Texte.alnum?(text[i - 1]) || "@.".include?(text[i - 1]))
          next if j < text.length &&
                  (Texte.alnum?(text[j]) || (text[j] == "." && Texte.alnum?(text[j + 1])))

          surface = text[i...j]
          next if exige_maj && !Texte.majuscule?(surface) && !surface.match?(/\p{Nd}/)
          # « 5000 € » est un montant, pas une raison sociale
          apres = text[j, 12].to_s
          next if surface.delete(" ").match?(/\A\p{Nd}+\z/) &&
                  APRES_MONTANT.match(apres)&.begin(0) == 0

          Texte.occuper(pris, i, j)
          spans << { start: i, end: j, type: type, value: surface }
        end
      end
      spans.sort_by { |s| s[:start] }
    end

    private

    def entree(ligne)
      ligne = ligne.to_s.partition("#").first.strip
      return if ligne.empty?

      valeur, egal, type = ligne.partition("=")
      valeur = valeur.strip
      type = egal.empty? ? "COMPANY" : type.strip.upcase
      return if valeur.length < 2

      [Texte.plier(valeur), type.empty? ? "COMPANY" : type, valeur]
    end
  end
end
