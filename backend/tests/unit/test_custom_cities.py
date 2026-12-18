import json
from src.providers.geo_provider import MockGeoProvider
from src.handlers.analyze_route import lambda_handler

def test_destination_and_return():
    g=MockGeoProvider()
    a,b=[g.search_places(q)[0] for q in ('Kanpur','Varanasi')]
    for start,end in [(a,b),(b,a)]:
        for route in g.calculate_routes(start,end):
            assert route['isMockRoute']
            assert route['coordinates'][0]==(start['lat'],start['lng'])
            assert route['coordinates'][-1]==(end['lat'],end['lng'])
            assert len(set(route['coordinates'])) > 1

def test_reject_identical_endpoints():
    k=MockGeoProvider().search_places("Kanpur")[0]
    response=lambda_handler({'body':json.dumps({'origin':k,'destination':k})})
    assert response['statusCode']==400 and 'different' in response['body']
