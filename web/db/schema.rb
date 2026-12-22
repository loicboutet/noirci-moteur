# This file is auto-generated from the current state of the database. Instead
# of editing this file, please use the migrations feature of Active Record to
# incrementally modify your database, and then regenerate this schema definition.
#
# This file is the source Rails uses to define your schema when running `bin/rails
# db:schema:load`. When creating a new database, `bin/rails db:schema:load` tends to
# be faster and is potentially less error prone than running all of your
# migrations from scratch. Old migrations may fail to apply correctly if those
# migrations use external dependencies or application code.
#
# It's strongly recommended that you check this file into your version control system.

ActiveRecord::Schema[8.1].define(version: 2026_12_22_000000) do
  create_table "achats", force: :cascade do |t|
    t.integer "centimes", null: false
    t.integer "compte_id"
    t.datetime "created_at", null: false
    t.integer "mots", null: false
    t.string "pack", null: false
    t.string "stripe_session_id", null: false
    t.datetime "updated_at", null: false
    t.index ["compte_id"], name: "index_achats_on_compte_id"
    t.index ["stripe_session_id"], name: "index_achats_on_stripe_session_id", unique: true
  end

  create_table "cles", force: :cascade do |t|
    t.integer "compte_id", null: false
    t.datetime "created_at", null: false
    t.datetime "derniere_utilisation"
    t.string "empreinte"
    t.string "libelle"
    t.string "prefixe"
    t.datetime "revoquee_le"
    t.datetime "updated_at", null: false
    t.index ["compte_id"], name: "index_cles_on_compte_id"
    t.index ["empreinte"], name: "index_cles_on_empreinte", unique: true
  end

  create_table "coffres", force: :cascade do |t|
    t.text "charge"
    t.integer "compte_id", null: false
    t.datetime "created_at", null: false
    t.datetime "expire_le"
    t.string "reference"
    t.datetime "updated_at", null: false
    t.index ["compte_id"], name: "index_coffres_on_compte_id"
    t.index ["reference"], name: "index_coffres_on_reference", unique: true
  end

  create_table "comptes", force: :cascade do |t|
    t.boolean "actif", default: true, null: false
    t.datetime "created_at", null: false
    t.integer "credits_mots", default: 0, null: false
    t.string "email"
    t.string "mot_de_passe_digest"
    t.string "plan"
    t.string "stripe_client_id"
    t.datetime "updated_at", null: false
    t.index ["email"], name: "index_comptes_on_email", unique: true
  end

  create_table "consommations", force: :cascade do |t|
    t.integer "cle_id"
    t.integer "compte_id", null: false
    t.datetime "created_at", null: false
    t.integer "mots", default: 0, null: false
    t.string "route"
    t.datetime "updated_at", null: false
    t.index ["cle_id"], name: "index_consommations_on_cle_id"
    t.index ["compte_id"], name: "index_consommations_on_compte_id"
  end

  create_table "sessions", force: :cascade do |t|
    t.string "agent"
    t.integer "compte_id", null: false
    t.datetime "created_at", null: false
    t.string "ip"
    t.string "jeton"
    t.datetime "updated_at", null: false
    t.index ["compte_id"], name: "index_sessions_on_compte_id"
    t.index ["jeton"], name: "index_sessions_on_jeton", unique: true
  end

  add_foreign_key "achats", "comptes", on_delete: :nullify
  add_foreign_key "cles", "comptes"
  add_foreign_key "coffres", "comptes"
  add_foreign_key "consommations", "cles"
  add_foreign_key "consommations", "comptes"
  add_foreign_key "sessions", "comptes"
end
