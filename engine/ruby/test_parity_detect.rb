# Parite de la couche regex : Ruby vs spans attendus (produits par le Python)
require "set"
require "json"
require_relative "noirci/regex_layer"

cases = JSON.parse(File.read(File.join(__dir__, "detect_cases.json")))
ok = ko = 0
cases.each do |c|
  got = Noirci::RegexLayer.detect(c["text"]).map { |s| [s[:type], s[:value]] }.sort
  want = c["spans"].map { |s| [s[0], s[1]] }.sort
  if got == want
    ok += 1
  else
    ko += 1
    puts "KO #{c['id']}"
    puts "  ruby   : #{got.inspect}"
    puts "  python : #{want.inspect}" if ko <= 4
  end
end
puts "\n#{ok} conformes, #{ko} divergences"
exit(ko.zero? ? 0 : 1)
