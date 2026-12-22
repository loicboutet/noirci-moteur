require "test_helper"

class CompteTest < ActiveSupport::TestCase
  setup do
    @compte = Compte.create!(email: "solde@exemple.fr", mot_de_passe: "motdepasse123", credits_mots: 100)
    @compte.consommations.create!(mots: Compte::OFFERT_PAR_MOIS, route: "test")
  end

  test "deux requetes qui ont lu le meme solde ne le depassent pas" do
    premiere = Compte.find(@compte.id)
    seconde = Compte.find(@compte.id)

    assert premiere.consommer!(mots: 100, route: "test")
    assert_not seconde.consommer!(mots: 100, route: "test")
    assert_equal 0, @compte.reload.credits_mots
  end

  test "les messages d'erreur sont en francais" do
    compte = Compte.new(email: "solde@exemple.fr", mot_de_passe: "court")
    assert_not compte.valid?
    assert_includes compte.errors.full_messages, "L'adresse électronique est déjà utilisée"
    assert_includes compte.errors.full_messages, "Le mot de passe est trop court (10 caractères au minimum)"
  end
end
