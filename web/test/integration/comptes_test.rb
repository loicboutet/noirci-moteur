require "test_helper"

class ComptesTest < ActionDispatch::IntegrationTest
  setup do
    @compte = Compte.create!(email: "adieu@exemple.fr", mot_de_passe: "motdepasse123")
    cle, = Cle.emettre(compte: @compte)
    @compte.consommer!(mots: 3, route: "test", cle: cle)
    Coffre.deposer(compte: @compte, table: { "tokens" => {} })
    Achat.crediter!(stripe_session_id: "cs_adieu", compte_id: @compte.id, pack: Pack.trouver("detail"))
    post connexion_path, params: { email: @compte.email, mot_de_passe: "motdepasse123" }
  end

  test "la suppression exige le mot de passe" do
    assert_no_difference "Compte.count" do
      delete compte_path, params: { mot_de_passe: "faux" }
    end
    assert_redirected_to tableau_de_bord_path
  end

  test "supprimer son compte efface tout, sauf la piece d'achat detachee" do
    delete compte_path, params: { mot_de_passe: "motdepasse123" }

    assert_redirected_to racine_path
    assert_equal [ 0, 0, 0, 0, 0 ], [ Compte, Cle, Coffre, Consommation, Session ].map(&:count)
    assert_nil Achat.sole.compte_id
    get tableau_de_bord_path
    assert_redirected_to connexion_path
  end
end
