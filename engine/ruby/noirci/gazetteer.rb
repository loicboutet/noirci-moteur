# frozen_string_literal: true

require_relative "regles"

# Gazetteers deterministes : communes (INSEE) et denominations d'entreprises
# (SIRENE + marques Wikidata, filtrees par le lexique francais).
# Port de bench/detect/gazetteer.py et gazetteer_company.py.
module Noirci
  module Gazetteer
    DATA = File.expand_path("../../../data", __dir__)

    module_function

    def normalize(str)
      s = str.unicode_normalize(:nfd).gsub(/\p{Mn}/, "").upcase
      s.gsub(/[^A-Z0-9]+/, " ").strip
    end

    # --- communes -----------------------------------------------------------
    CITY_CONTEXT = Regles.motif(Regles::BRUT["commune_contexte"])
    CITY_WINDOW = Regles::BRUT["commune_fenetre"]
    CANDIDATE = Regles.motif(Regles::BRUT["commune_candidat"])
    MOT_DE_NOM = /[\p{L}\p{N}_À-ÿœŒ']+/

    def cle_commune(str)
      s = str.gsub("St-", "Saint-").gsub("Ste-", "Sainte-")
             .gsub("St ", "Saint ").gsub("Ste ", "Sainte ")
      Texte.sans_accents(s).gsub(/[- ']+/, " ").downcase.strip
    end

    # [noms en plusieurs mots, noms d'un mot, longueur maximale en mots]
    def cities
      @cities ||= begin
        multi = {}
        mono = {}
        max = 1
        File.foreach(File.join(Regles::DONNEES, "gazetteer_communes.txt"), encoding: "utf-8") do |line|
          key = cle_commune(line.chomp)
          words = key.split.size
          max = words if words > max
          (words > 1 ? multi : mono)[key] = true
        end
        [multi, mono, max].freeze
      end
    end

    def detect_cities(text)
      multi, mono, max_words = cities
      spans = []
      Texte.chaque(CANDIDATE, text) do |m|
        debut = m.begin(0)
        surface_complete = m[0]
        count = surface_complete.split(/[- ]/).reject(&:empty?).size
        fins = []
        surface_complete.scan(MOT_DE_NOM) { fins << debut + Regexp.last_match.end(0) }
        [count, max_words].min.downto(1) do |n|
          stop = fins[n - 1] || debut
          surface = text[debut...stop]
          key = cle_commune(surface)
          if multi[key]
            spans << { start: debut, end: stop, type: "CITY", value: surface }
            break
          elsif mono[key]
            before = text[[0, debut - CITY_WINDOW].max...debut]
            if before.match?(CITY_CONTEXT)
              spans << { start: debut, end: stop, type: "CITY", value: surface }
            end
            break
          end
        end
      end
      spans
    end

    # --- entreprises (SQLite : 7,4 M de denominations) ----------------------
    CO_CONTEXT = /(?:soci[eé]t[eé]|agence|entreprise|[eé]tablissement|cabinet|\bchez\b|
                   [eé]diteur|prestataire|fournisseur|partenaire|client|plateforme|
                   outil|logiciel|solution|groupe|filiale|concurrent|via|avec)\s*\z/xi
    CO_WINDOW = 40
    CO_CANDIDATE = /\b[A-ZÀ-ÖØ-Þ][\wÀ-ÿ&'’.-]*(?:[ -][A-ZÀ-ÖØ-Þ0-9][\wÀ-ÿ&'’.-]*){0,4}/

    def companies_db
      return @companies_db if defined?(@companies_db)

      @companies_db = begin
        path = File.join(DATA, "gazetteer_sirene.db")
        # base SIRENE facultative : elle n'est plus livree, et la gem n'est
        # chargee que si le fichier existe
        if File.exist?(path)
          require "sqlite3"
          SQLite3::Database.new(path, readonly: true)
        end
      end
    end

    def lookup_company(name)
      db = companies_db
      return nil unless db

      @co_cache ||= {}
      return @co_cache[name] if @co_cache.key?(name)

      row = db.get_first_row("SELECT mono FROM co WHERE name = ?", [name])
      @co_cache[name] = row&.first
    end

    def detect_companies(text)
      return [] unless companies_db

      spans = []
      text.to_enum(:scan, CO_CANDIDATE).each do
        m = Regexp.last_match
        words = m[0].sub(/[.,;:!?)]+\z/, "").split
        [words.length, 5].min.downto(1) do |n|
          candidate = words[0, n].join(" ").sub(/[.,;:!?)]+\z/, "")
          next if candidate.length < 4

          mono = lookup_company(normalize(candidate))
          next if mono.nil?

          unless mono == 2 && candidate.length >= 5
            before = text[[0, m.begin(0) - CO_WINDOW].max...m.begin(0)]
            break unless before&.match?(CO_CONTEXT)
          end
          stop = m.begin(0) + candidate.length
          spans << { start: m.begin(0), end: stop, type: "COMPANY",
                     value: text[m.begin(0)...stop] }
          break
        end
      end
      spans
    end
  end
end
