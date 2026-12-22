# Aucun parametre recu ne s'ecrit dans les journaux.
#
# Le service promet de ne rien conserver des textes. Une liste de noms a
# masquer oublie forcement le prochain parametre : on inverse donc la regle.
# Rien n'est journalise en dehors du controleur, de l'action et du format,
# ni les valeurs ni les noms (un « -d texte=... » non encode transforme un
# morceau du texte en nom de parametre).

# Liste blanche, pour tout ce qui passe par le filtre : rapports d'erreur,
# inspection des modeles, requetes SQL du niveau debug.
Rails.application.config.filter_parameters += [ /\A(?!(?:controller|action|format)\z)/ ]

module JournalSansDonnees
  # la ligne « Parameters: » et les rapports d'erreur
  def filtered_parameters
    path_parameters.slice(:controller, :action, :format).stringify_keys
  end

  # la ligne « Started » : ni chaine de requete, ni reference de dossier
  def filtered_path = path.sub(%r{(/v1/restore/)[^/]+}, '\1[FILTRÉ]')
end

ActiveSupport.on_load(:action_dispatch_request) { prepend JournalSansDonnees }

# Un corps JSON mal forme : le message de l'analyseur cite le corps, et Rails
# l'ecrirait avec l'erreur. On ne leve rien, l'API repond « illisible ».
Rails.application.config.after_initialize do
  ActionDispatch::Request.parameter_parsers = ActionDispatch::Request.parameter_parsers.merge(
    json: lambda do |brut|
      donnees = ActiveSupport::JSON.decode(brut)
      donnees.is_a?(Hash) ? donnees : { "_json" => donnees }
    rescue JSON::ParserError
      { "_corps_illisible" => true }
    end
  )
end
