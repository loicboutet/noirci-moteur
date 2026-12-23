# frozen_string_literal: true

require_relative "regles"

# Outils et plateformes grand public : hors perimetre de masquage. Masquer
# « Zoom » ou « Stripe » ne protege personne et abime le texte.
# Port de bench/detect/tools_filter.py.
module Noirci
  module ToolsFilter
    LISTE = File.join(Regles::DONNEES, "tools_grand_public.txt")

    INVRAISEMBLABLES = Regles::BRUT["invraisemblables"].transform_values { |m| Regles.motif(m) }.freeze
    MOTS_COURANTS = Regles::BRUT["mots_courants"].to_set.freeze
    SEPARATEUR = Regles.motif(Regles::BRUT["separateur_outils"])

    module_function

    def normaliser(str)
      Texte.sans_accents(str.downcase).gsub(/[^a-z0-9]+/, " ").strip
    end

    def outils
      @outils ||= if File.exist?(LISTE)
                    File.readlines(LISTE, encoding: "utf-8")
                        .reject { |l| l.strip.empty? }.map { |l| normaliser(l) }.to_set
                  else
                    warn "noirci : #{LISTE} absent, les outils grand public seront masques"
                    Set.new
                  end
    end

    def outil?(valeur)
      v = normaliser(valeur)
      return false if v.empty?
      return true if outils.include?(v)

      mots = v.split
      mots.size <= 2 && outils.include?(mots.first)
    end

    # Vrai si la valeur ne peut pas etre une donnee du type annonce : une heure
    # n'est pas une date, « HT » n'est pas un montant.
    def invraisemblable?(type, valeur)
      return true if INVRAISEMBLABLES[type]&.match?(valeur)
      return true if type == "COMPANY" && MOTS_COURANTS.include?(normaliser(valeur))
      return false unless %w[COMPANY URL].include?(type)

      # « Outlook, Teams, Copilot » : une liste d'outils n'est pas un nom
      noms = valeur.split(SEPARATEUR).reject { |n| n.strip.empty? }
      noms.size > 1 && noms.all? { |n| outil?(n) || MOTS_COURANTS.include?(normaliser(n)) }
    end

    # retire les outils grand public et ce qui ne peut pas etre une donnee
    def filtrer(spans)
      spans.reject do |s|
        (s[:type] == "COMPANY" && outil?(s[:value])) || invraisemblable?(s[:type], s[:value])
      end
    end
  end
end
