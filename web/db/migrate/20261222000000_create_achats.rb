class CreateAchats < ActiveRecord::Migration[8.1]
  def change
    create_table :achats do |t|
      t.references :compte, foreign_key: { on_delete: :nullify }
      t.string :stripe_session_id, null: false
      t.string :pack, null: false
      t.integer :mots, null: false
      t.integer :centimes, null: false
      t.timestamps
    end
    add_index :achats, :stripe_session_id, unique: true
  end
end
