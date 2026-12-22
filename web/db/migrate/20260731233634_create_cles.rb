class CreateCles < ActiveRecord::Migration[8.1]
  def change
    create_table :cles do |t|
      t.references :compte, null: false, foreign_key: true
      t.string :libelle
      t.string :empreinte
      t.string :prefixe
      t.datetime :derniere_utilisation
      t.datetime :revoquee_le

      t.timestamps
    end
    add_index :cles, :empreinte, unique: true
  end
end
