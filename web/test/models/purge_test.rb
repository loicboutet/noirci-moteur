require "test_helper"
require "fugit"

class PurgeTest < ActiveSupport::TestCase
  setup { @compte = Compte.create!(email: "purge@exemple.fr", mot_de_passe: "motdepasse123") }

  test "les purges sont planifiees en production et font ce qu'elles disent" do
    taches = YAML.load_file(Rails.root.join("config", "recurring.yml")).fetch("production")
    vieux = Coffre.deposer(compte: @compte, table: { "tokens" => {} })
    vieux.update!(expire_le: 1.minute.ago)
    vivant = Coffre.deposer(compte: @compte, table: { "tokens" => {} })
    perimee = @compte.sessions.create!(created_at: (Session::DUREE + 1.day).ago)

    %w[purger_les_tables_expirees purger_les_sessions_expirees].each do |nom|
      tache = taches.fetch(nom)
      assert_kind_of Fugit::Cron, Fugit.parse(tache.fetch("schedule"), multi: :fail)
      eval(tache.fetch("command")) # ce que fait SolidQueue::RecurringJob
    end

    assert_equal [ vivant.id ], Coffre.pluck(:id)
    assert_not Session.exists?(perimee.id)
  end

  test "la production fait tourner Solid Queue dans Puma" do
    assert_match(/SOLID_QUEUE_IN_PUMA: true/, Rails.root.join("config", "deploy.yml").read)
    assert_match(/plugin :solid_queue if ENV\["SOLID_QUEUE_IN_PUMA"\]/, Rails.root.join("config", "puma.rb").read)
  end
end
