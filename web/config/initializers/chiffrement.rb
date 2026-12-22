# Chiffrement au repos des tables de correspondance (Coffre#charge).
#
# En production les cles viennent de l'environnement : elles ne doivent
# exister ni dans le depot, ni dans une image. Leur absence au demarrage
# d'un vrai serveur est une ERREUR FATALE, volontairement : une table de
# correspondance en clair serait pire que pas de service du tout.
#
# Exception : la construction de l'image. `assets:precompile` demarre
# l'application en mode production pour compiler le CSS, alors que les
# secrets ne sont legitimement pas la. Rails signale ce moment en posant
# SECRET_KEY_BASE_DUMMY ; on s'en sert pour distinguer « on fabrique
# l'image » de « on sert des requetes ». Un vrai demarrage sans cles echoue
# toujours.
Rails.application.config.to_prepare do
  config = Rails.application.config.active_record.encryption
  construction = ENV["SECRET_KEY_BASE_DUMMY"].present?

  if Rails.env.production? && !construction
    config.primary_key = ENV.fetch("CHIFFREMENT_CLE_PRIMAIRE")
    config.deterministic_key = ENV.fetch("CHIFFREMENT_CLE_DETERMINISTE")
    config.key_derivation_salt = ENV.fetch("CHIFFREMENT_SEL")
  else
    # Cles fixes, non secretes. En developpement elles evitent que chaque
    # redemarrage rende illisibles les coffres existants ; pendant la
    # construction elles ne chiffrent jamais rien de reel.
    config.primary_key = "developpement-cle-primaire-non-secrete"
    config.deterministic_key = "developpement-cle-deterministe-non-secrete"
    config.key_derivation_salt = "developpement-sel-non-secret"
  end
end
