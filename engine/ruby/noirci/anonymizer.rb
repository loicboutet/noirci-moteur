# frozen_string_literal: true

# Moteur de reversibilite : jetons TYPE_n, table valeur/jeton par dossier,
# restauration tolerante et en streaming.
# Port de engine/anonymizer.py — le harness Python est le juge de parite.
module Noirci
  SYSTEM_HINT = "Le texte contient des jetons d'anonymisation de la forme " \
                "TYPE_n (ex. PERSON_1, IBAN_2). Traite chaque jeton comme une " \
                "valeur exacte et opaque : recopie-le tel quel, sans le " \
                "traduire, le decliner ni le reformuler."

  TITLES = /\A(?:M\.|Mme|Mlle|Me|Dr|Monsieur|Madame|Maître|Maitre)\s+/i

  # Table de correspondance d'un dossier. Serialisable en Hash (JSON/SQLite).
  class Table
    attr_reader :tokens

    def initialize(tokens: {}, keys: {}, counts: {})
      @tokens = tokens   # jeton => valeur
      @keys = keys       # cle de coherence => jeton
      @counts = counts   # type => compteur
    end

    def token_for(etype, value)
      key = self.class.value_key(etype, value)
      return @keys[key] if @keys.key?(key)

      @counts[etype] = (@counts[etype] || 0) + 1
      token = "#{etype}_#{@counts[etype]}"
      @keys[key] = token
      @tokens[token] = value
      token
    end

    # garde la surface la plus riche pour la restauration
    def observe(token, value)
      @tokens[token] = value if value.length > (@tokens[token] || "").length
    end

    def to_h
      { "tokens" => @tokens, "keys" => @keys, "counts" => @counts }
    end

    def self.from_h(hash)
      new(tokens: hash["tokens"] || {}, keys: hash["keys"] || {},
          counts: hash["counts"] || {})
    end

    # --- normalisation des cles de coherence ------------------------------
    def self.strip_accents(str)
      str.unicode_normalize(:nfd).gsub(/\p{Mn}/, "")
    end

    def self.person_key(value)
      v = value.strip.sub(TITLES, "")
      tokens = v.split(/\s+/).reject { |t| t.match?(/\A[A-Z]\.\z/) }
      last = tokens.last || v
      strip_accents(last).downcase
    end

    def self.value_key(etype, value)
      return "person:#{person_key(value)}" if etype == "PERSON"

      "#{etype.downcase}:#{value.gsub(/[\s\n]/, '').downcase}"
    end
  end

  module_function

  # spans : [{start:, end:, type:, value:}] non chevauchants (sortie du
  # detecteur). types : ensemble des types A MASQUER (nil = tous).
  def pseudonymize(text, spans, table: nil, types: nil)
    table ||= Table.new
    out = []
    pos = 0
    spans.sort_by { |s| s[:start] }.each do |s|
      next if types && !types.include?(s[:type])
      next if s[:start] < pos

      token = table.token_for(s[:type], s[:value])
      table.observe(token, s[:value])
      out << text[pos...s[:start]]
      out << token
      pos = s[:end]
    end
    out << text[pos..]
    [out.join, table]
  end

  TOKEN_CORE = /\b[A-Z][A-Z_]*_\d+\b/

  def token_pattern(table)
    alts = table.tokens.keys.sort_by { |t| -t.length }
    return /(?!x)x/ if alts.empty?

    joined = alts.map { |t| Regexp.escape(t) }.join("|")
    # tolerance : gras/italique markdown ou backticks colles au jeton
    /(?:\*\*|__|`|\*)?(#{joined})(?:\*\*|__|`|\*)?/i
  end

  # -> { text:, restored:, unknown:, unused: }
  #
  # `unknown` liste les jetons presents dans le texte mais absents de la
  # table : c'est le signe que le LLM en a invente, et le client doit le
  # savoir plutot que de recevoir un texte a moitie restaure en silence.
  def restore(text, table)
    seen = {}
    upper = table.tokens.keys.to_h { |t| [t.upcase, t] }
    restored = text.gsub(token_pattern(table)) do
      token = upper[Regexp.last_match(1).upcase]
      if token
        seen[token] = true
        table.tokens[token]
      else
        Regexp.last_match(0)
      end
    end
    { text: restored,
      restored: seen.size,
      unknown: restored.scan(TOKEN_CORE),
      unused: (table.tokens.keys - seen.keys).sort }
  end

  # Restauration au fil de l'eau (reponse LLM en streaming) : bufferise une
  # fin de chunk qui pourrait etre un debut de jeton coupe.
  class StreamRestorer
    TAIL = 24
    PARTIAL = /(?:\*\*|__|`|\*)?[A-Z][A-Z_]{0,18}(?:_\d{0,4})?\z/

    def initialize(table)
      @table = table
      @pattern = Noirci.token_pattern(table)
      @upper = table.tokens.keys.to_h { |t| [t.upcase, t] }
      @buffer = ""
      @seen = {}
    end

    def feed(chunk)
      data = @buffer + chunk
      tail = data[-TAIL..] || data
      m = PARTIAL.match(tail)
      cut = m ? data.length - (tail.length - m.begin(0)) : data.length
      ready = data[0, cut]
      @buffer = data[cut..] || ""
      substitute(ready)
    end

    def flush
      out = substitute(@buffer)
      @buffer = ""
      out
    end

    def report
      { restored: @seen.size, unused: (@table.tokens.keys - @seen.keys).sort }
    end

    private

    def substitute(str)
      str.gsub(@pattern) do
        token = @upper[Regexp.last_match(1).upcase]
        if token
          @seen[token] = true
          @table.tokens[token]
        else
          Regexp.last_match(0)
        end
      end
    end
  end
end
