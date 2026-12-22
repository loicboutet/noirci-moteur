class CreateComptes < ActiveRecord::Migration[8.1]
  def change
    create_table :comptes do |t|
      t.string :email
      t.string :mot_de_passe_digest
      t.string :plan
      t.string :stripe_client_id
      t.boolean :actif, null: false, default: true
      t.integer :credits_mots, null: false, default: 0

      t.timestamps
    end
    add_index :comptes, :email, unique: true
  end
end
