xml.instruct!
xml.urlset xmlns: "http://www.sitemaps.org/schemas/sitemap/0.9" do
  @adresses.each do |adresse|
    xml.url { xml.loc adresse }
  end
end
