# Point d'entree unique vers le moteur de detection.
#
# Le modele ONNX pese 186 Mo et met environ 500 ms a se charger : on le
# garde en memoire pour la duree du processus. Mesure sur ce serveur,
# environ 2 900 caracteres par seconde sur processeur, sans carte graphique.
class Moteur
  include Singleton

  # Un appel a la fois : un texte geant ferait attendre tout le monde. A
  # 20 000 caracteres, l'attente reste de l'ordre de quelques dizaines de
  # secondes au pire.
  TEXTE_MAX = 20_000

  MODELE = Rails.root.join("..", "models", "noirci").expand_path

  def initialize = @verrou = Mutex.new

  # ONNX Runtime n'est pas garanti sur en acces concurrent sur une meme
  # session : on serialise. A monter en pool de sessions quand la charge
  # le justifiera.
  def detecter(texte) = @verrou.synchronize { pipeline.detect(texte) }

  def pseudonymiser(texte, types: nil)
    Noirci.pseudonymize(texte, detecter(texte), table: Noirci::Table.new, types: types)
  end

  def restaurer(texte, table) = Noirci.restore(texte, table)

  def disponible? = MODELE.exist?

  private

  def pipeline
    @pipeline ||= Noirci::Pipeline.new(model: disponible? ? Noirci::Ner.new(MODELE.to_s) : nil)
  end
end
