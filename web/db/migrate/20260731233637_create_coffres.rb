class CreateCoffres < ActiveRecord::Migration[8.1]
  def change
    create_table :coffres do |t|
      t.references :compte, null: false, foreign_key: true
      t.string :reference
      t.text :charge
      t.datetime :expire_le

      t.timestamps
    end
    add_index :coffres, :reference, unique: true
  end
end
