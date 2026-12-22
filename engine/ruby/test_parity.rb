# Test de parite Ruby <-> Python : memes entrees, memes sorties exigees.
require "json"
require_relative "noirci/checksums"
require_relative "noirci/anonymizer"

fails = 0
def check(label, got, want)
  ok = got == want
  puts "#{ok ? '  ok ' : '  KO '} #{label}#{ok ? '' : " (got #{got.inspect}, want #{want.inspect})"}"
  ok
end

puts "== checksums (vecteurs generes par le Python)"
vecs = JSON.parse(File.read(File.join(__dir__, "parity_vectors.json")))
vecs["iban"].each { |v, want| fails += 1 unless check("iban #{v}", Noirci::Checksums.iban_valid?(v), want) }
vecs["nir"].each { |v, want| fails += 1 unless check("nir #{v}", Noirci::Checksums.nir_valid?(v), want) }
vecs["siren"].each { |v, want| fails += 1 unless check("siren #{v}", Noirci::Checksums.siren_valid?(v), want) }
vecs["tva"].each { |v, want| fails += 1 unless check("tva #{v}", Noirci::Checksums.tva_fr_valid?(v), want) }

puts "== reversibilite"
text = "Jean Dupont vire 4 820,50 € depuis FR7630004008280001123456789 le 12/06/2026. M. Dupont confirme."
spans = [
  { start: 0, end: 11, type: "PERSON", value: "Jean Dupont" },
  { start: 17, end: 27, type: "AMOUNT", value: "4 820,50 €" },
  { start: 35, end: 62, type: "IBAN", value: "FR7630004008280001123456789" },
  { start: 66, end: 76, type: "DATE", value: "12/06/2026" },
  { start: 78, end: 87, type: "PERSON", value: "M. Dupont" },
]
masked, table = Noirci.pseudonymize(text, spans)
fails += 1 unless check("variantes -> meme jeton", masked.scan("PERSON_1").size, 2)
fails += 1 unless check("pas de PERSON_2", masked.include?("PERSON_2"), false)
fails += 1 unless check("aucune valeur en clair", masked.include?("Dupont"), false)

r = Noirci.restore(masked, table)
fails += 1 unless check("restauration exacte", r[:text].include?("Jean Dupont"), true)
fails += 1 unless check("aucun jeton inconnu", r[:unknown], [])

puts "== politique de types (montants en clair)"
m2, t2 = Noirci.pseudonymize(text, spans, types: ["PERSON"])
fails += 1 unless check("montant conserve", m2.include?("4 820,50 €"), true)
fails += 1 unless check("personne masquee", m2.include?("PERSON_1"), true)

puts "== streaming (jeton coupe entre deux chunks)"
sr = Noirci::StreamRestorer.new(table)
out = sr.feed("Le compte IBA") + sr.feed("N_1 est a PERS") + sr.feed("ON_1.") + sr.flush
fails += 1 unless check("streaming", out, "Le compte FR7630004008280001123456789 est a Jean Dupont.")

puts(fails.zero? ? "\nPARITE OK" : "\n#{fails} ECHECS")
exit(fails.zero? ? 0 : 1)
