# Essai en direct depuis la landing, sans compte et sans clé.
#
# C'est la meilleure demonstration possible : le visiteur colle SON texte.
# Deux garde-fous, parce que le point d'entree est public : une limite de
# debit par adresse, et un texte plafonne. Rien n'est conserve, pas meme la
# table de correspondance, qui est renvoyee dans la reponse.
class EssaisController < ApplicationController
  sans_connexion

  PLAFOND = 1_500

  rate_limit to: 12, within: 1.minute,
             with: -> { rendre_limite("Trop d'essais d'affilée. Reprenez dans une minute.") }

  def create
    texte = params[:texte].to_s
    return rendre_limite("Collez un texte pour voir ce que ça donne.") if texte.strip.empty?
    return rendre_limite("L'essai est limité à #{PLAFOND} caractères. L'API, non.") if texte.length > PLAFOND

    dates_montants = ActiveModel::Type::Boolean.new.cast(params[:dates_montants])
    masque, table, en_clair = Moteur.instance.essayer(texte, dates_montants: dates_montants)
    @resultat = { masque: masque, entites: table.tokens.size, en_clair: en_clair,
                  mots: Consommation.compter_mots(texte),
                  correspondances: table.tokens.sort_by { |jeton, _| jeton } }
    render :create
  end

  private

  def rendre_limite(message)
    @erreur = message
    render :create, status: :ok
  end
end
