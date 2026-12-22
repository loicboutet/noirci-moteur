# Le moteur vit dans engine/ruby/ a la racine du depot : le meme code que le
# harness Python juge en parite (69 vecteurs, 23 types). On l'ajoute au
# LOAD_PATH plutot que d'en dupliquer une copie qui divergerait.
racine = Rails.root.join("..", "engine", "ruby").expand_path
$LOAD_PATH.unshift(racine.to_s) unless $LOAD_PATH.include?(racine.to_s)

require "noirci/pipeline"
require "noirci/anonymizer"
require "noirci/ner"
