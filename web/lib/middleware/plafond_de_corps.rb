# Refuse un corps de requete geant avant que Rails ne le lise et ne l'analyse.
# La limite de caracteres sur le texte vient trop tard pour ca.
class PlafondDeCorps
  OCTETS_MAX = 1_000_000

  def initialize(app) = @app = app

  def call(env)
    return @app.call(env) if env["CONTENT_LENGTH"].to_i <= OCTETS_MAX

    message = JSON.generate(erreur: "requête trop grosse : 1 Mo au maximum par appel")
    [ 413, { "content-type" => "application/json; charset=utf-8" }, [ message ] ]
  end
end
