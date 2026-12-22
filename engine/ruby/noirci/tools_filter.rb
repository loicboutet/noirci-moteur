# frozen_string_literal: true

require_relative "regles"

# Outils et plateformes grand public : hors perimetre de masquage. Masquer
# « Zoom » ou « Stripe » ne protege personne et abime le texte.
# Port de bench/detect/tools_filter.py.
module Noirci
  module ToolsFilter
    LISTE = File.join(Regles::DONNEES, "tools_grand_public.txt")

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

    def filtrer(spans)
      spans.reject { |s| s[:type] == "COMPANY" && outil?(s[:value]) }
    end
  end
end
