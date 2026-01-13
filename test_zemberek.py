from zemberek import TurkishMorphology

morphology = TurkishMorphology.create_with_defaults()

sentence = "İstanbul'da hava nasıl olacak?"
analysis = morphology.analyze_and_disambiguate(sentence)


lemmas = [sa.item.lemma for sa in analysis.best_analysis()]
print(lemmas)
