Rails.application.routes.draw do
  root "pages#accueil", as: :racine
  get "mesures", to: "pages#mesures"
  get "mentions-legales", to: "pages#mentions_legales", as: :mentions_legales
  get "confidentialite", to: "pages#confidentialite"
  get "conditions", to: "pages#conditions"
  get "conditions-de-vente", to: "pages#conditions_de_vente", as: :conditions_de_vente
  get "robots.txt", to: "referencement#robots", format: false
  get "sitemap.xml", to: "referencement#sitemap", format: false, defaults: { format: :xml }

  post "essai", to: "essais#create"
  get "telechargements", to: "telechargements#index"

  get  "inscription", to: "inscriptions#new"
  post "inscription", to: "inscriptions#create"
  get  "connexion", to: "sessions#new"
  post "connexion", to: "sessions#create"
  delete "deconnexion", to: "sessions#destroy"

  get "espace", to: "tableaux_de_bord#show", as: :tableau_de_bord
  resources :cles, only: %i[create destroy]
  delete "compte", to: "comptes#destroy"
  post "achats", to: "achats#create"
  post "stripe/webhook", to: "webhooks_stripe#create", as: :webhook_stripe

  namespace :v1 do
    post "detect", to: "detections#create"
    post "anonymize", to: "pseudonymisations#create"
    post "restore", to: "restaurations#create"
    delete "restore/:dossier_id", to: "restaurations#destroy"
  end

  get "up", to: "rails/health#show"
end
