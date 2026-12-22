# frozen_string_literal: true

# Le pipeline Ruby de production, au format du banc de parite : JSONL
# {"id", "text"} en entree, {"id", "entities"} en sortie.
#
#   ruby engine/parite/detecter.rb [--sans-modele] [--vocabulaire F]
require "json"

racine = File.expand_path("../..", __dir__)
$LOAD_PATH.unshift(File.join(racine, "engine", "ruby"))
require "noirci/pipeline"

modele = nil
unless ARGV.include?("--sans-modele")
  require "noirci/ner"
  dossier = ENV["NOIRCI_MODELE"] || File.join(racine, "models", Noirci::Regles::DOSSIER_MODELE)
  modele = Noirci::Ner.new(dossier, threads: ENV["NOIRCI_FILS"]&.to_i)
end
i = ARGV.index("--vocabulaire")
pipeline = Noirci::Pipeline.new(model: modele, vocabulaire: i && ARGV[i + 1])

$stdin.set_encoding("utf-8")
$stdout.sync = true
$stdin.each_line do |ligne|
  doc = JSON.parse(ligne)
  puts JSON.generate(id: doc["id"], entities: pipeline.detect(doc["text"]))
end
