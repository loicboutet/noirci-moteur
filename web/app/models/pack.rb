# Les packs de credits vendus. Les prix vivent ici et nulle part ailleurs : la
# page, la session de paiement et le controle du webhook lisent la meme ligne.
# Toutes taxes comprises. Stripe refuse un paiement de moins de 0,50 €.
Pack = Data.define(:cle, :nom, :mots, :centimes) do
  def self.tous
    [ new(cle: "detail", nom: "Au détail", mots: 1_000_000, centimes: 450),
      new(cle: "volume", nom: "En volume", mots: 10_000_000, centimes: 2_250) ]
  end

  def self.trouver(cle) = tous.find { |pack| pack.cle == cle.to_s }
end
