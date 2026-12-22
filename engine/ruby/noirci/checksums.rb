# frozen_string_literal: true

# Validateurs d'identifiants francais a checksum.
# Port de bench/pii/checksums.py — le harness Python est le juge de parite.
module Noirci
  module Checksums
    module_function

    # --- Luhn (CB, SIREN, SIRET) -------------------------------------------
    def luhn_checksum(digits)
      total = 0
      digits.reverse.each_char.with_index do |ch, i|
        d = ch.to_i
        if i.odd?
          d *= 2
          d -= 9 if d > 9
        end
        total += d
      end
      total % 10
    end

    def luhn_valid?(digits)
      digits.match?(/\A\d+\z/) && luhn_checksum(digits).zero?
    end

    def siren_valid?(str)
      str.length == 9 && luhn_valid?(str)
    end

    def siret_valid?(str)
      str.length == 14 && luhn_valid?(str)
    end

    # --- NIR (n° de securite sociale, Corse 2A/2B) -------------------------
    def nir_key(nir13)
      s = nir13.upcase
      n = if s.include?("A")
            s.tr("A", "0").to_i - 1_000_000
          elsif s.include?("B")
            s.tr("B", "0").to_i - 2_000_000
          else
            s.to_i
          end
      97 - (n % 97)
    end

    def nir_valid?(str)
      s = str.delete(" ").upcase
      return false unless s.length == 15

      nir13 = s[0, 13]
      key = s[13, 2]
      return false unless key.match?(/\A\d{2}\z/)

      core = nir13.delete("AB")
      return false unless core.match?(/\A\d+\z/) && core.length >= 12

      nir_key(nir13) == key.to_i
    end

    # --- IBAN (mod 97, international) --------------------------------------
    def iban_mod97(iban)
      rearranged = iban[4..] + iban[0, 4]
      num = rearranged.each_char.map { |c| c.to_i(36).to_s }.join
      # Ruby gere les grands entiers nativement
      num.to_i % 97
    end

    def iban_valid?(str)
      s = str.delete(" \n").upcase
      return false if s.length < 15
      return false unless s[0, 2].match?(/\A[A-Z]{2}\z/) && s[2, 2].match?(/\A\d{2}\z/)

      iban_mod97(s) == 1
    end

    # --- TVA intracommunautaire FR ----------------------------------------
    def tva_fr_valid?(str)
      s = str.delete(" ").upcase
      return false unless s.length == 13 && s.start_with?("FR") && s[2..].match?(/\A\d+\z/)

      siren = s[4..]
      s[2, 2].to_i == (12 + 3 * (siren.to_i % 97)) % 97 && siren_valid?(siren)
    end

    def ip_valid?(str)
      parts = str.split(".")
      parts.length == 4 && parts.all? { |o| o.match?(/\A\d{1,3}\z/) && o.to_i <= 255 }
    end
  end
end
