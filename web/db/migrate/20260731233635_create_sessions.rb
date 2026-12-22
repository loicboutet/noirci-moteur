class CreateSessions < ActiveRecord::Migration[8.1]
  def change
    create_table :sessions do |t|
      t.references :compte, null: false, foreign_key: true
      t.string :jeton
      t.string :agent
      t.string :ip

      t.timestamps
    end
    add_index :sessions, :jeton, unique: true
  end
end
