class CreateConsommations < ActiveRecord::Migration[8.1]
  def change
    create_table :consommations do |t|
      t.references :compte, null: false, foreign_key: true
      t.references :cle, null: true, foreign_key: true
      t.string :route
      t.integer :mots, null: false, default: 0

      t.timestamps
    end
  end
end
