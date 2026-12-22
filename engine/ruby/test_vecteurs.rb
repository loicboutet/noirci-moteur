# frozen_string_literal: true

# Parite du pipeline Ruby sur les vecteurs figes produits par la reference
# Python (engine/parite/vecteurs.json). Sans modele partout ; avec modele si
# le modele local (ou NOIRCI_MODELE) est celui des vecteurs.
require "json"
require "digest"
require_relative "noirci/pipeline"

racine = File.expand_path("../..", __dir__)
vecteurs = JSON.parse(File.read(File.join(racine, "engine/parite/vecteurs.json"), encoding: "utf-8"))
dossier = ENV["NOIRCI_MODELE"] || File.join(racine, "models", Noirci::Regles::DOSSIER_MODELE)
onnx = File.join(dossier, "model_int8.onnx")

modeles = { "sans_modele" => nil }
if File.exist?(onnx) && Digest::SHA256.file(onnx).hexdigest == vecteurs["modele_sha256"]
  require_relative "noirci/ner"
  modeles["avec_modele"] = Noirci::Ner.new(dossier, threads: ENV["NOIRCI_FILS"]&.to_i)
elsif ENV["NOIRCI_EXIGE_MODELE"]
  abort "modele absent ou different de celui des vecteurs : #{dossier}"
else
  puts "modele des vecteurs absent : seuls les cas sans modele sont rejoues"
end

# Le modele int8 ne rend pas exactement les memes scores d'un processeur a
# l'autre : une etiquette peut basculer (PERSON / COMPANY) sans que rien ne
# cesse d'etre masque. NOIRCI_TOLERE_CALCUL=1 (en CI) compare alors les
# caracteres masques, et admet deux cas limites sur l'ensemble. Sans modele, ou
# sans cette variable, la comparaison reste exacte.
tolere = ENV["NOIRCI_TOLERE_CALCUL"] == "1"
masques = lambda do |texte, spans|
  chars = texte.chars
  spans.flat_map { |d, f, _| (d...f).select { |i| chars[i].match?(/[[:alnum:]]/) } }.uniq.sort
end

echecs = 0
limites = 0
modeles.each do |cle, modele|
  total = 0
  vecteurs["groupes"].each do |groupe|
    pipeline = Noirci::Pipeline.new(model: modele, vocabulaire: groupe["vocabulaire"])
    groupe["cas"].each do |cas|
      total += 1
      obtenu = pipeline.detect(cas["text"]).map { |s| [s[:start], s[:end], s[:type]] }
      next if obtenu == cas[cle]

      if tolere && modele
        next puts("etiquette differente, memes caracteres masques : #{cas['id']}") if masques[cas["text"], obtenu] == masques[cas["text"], cas[cle]]

        limites += 1
        next puts("cas limite #{cas['id']} : #{obtenu.inspect} / #{cas[cle].inspect}") if limites <= 2
      end

      echecs += 1
      puts "KO #{cas['id']} #{cle}\n  ruby      : #{obtenu.inspect}\n  reference : #{cas[cle].inspect}"
    end
  end
  puts "#{cle} : #{total} cas rejoues"
end
puts(echecs.zero? ? "PARITE OK" : "#{echecs} ECHECS")
exit(echecs.zero? ? 0 : 1)
