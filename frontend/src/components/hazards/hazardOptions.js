// The first six choices are also available directly on the reports page.
export const options = [
 ['DENSE_FOG','Dense fog','घना कोहरा','Lane markings disappear in fog near the toll plaza.','टोल प्लाज़ा के पास कोहरे में लेन की रेखाएँ नहीं दिख रही हैं।'],
 ['ACCIDENT','Accident','दुर्घटना','Two vehicles are blocking the left lane after the bridge.','पुल के बाद दो गाड़ियों से बाईं लेन बंद है।'],
 ['ROADWORK','Roadwork','सड़क निर्माण','Traffic goes through one lane beside the flyover.','फ्लाईओवर के पास सिर्फ़ एक लेन खुली है।'],
 ['POTHOLE','Pothole','गड्ढा','Deep pothole in the middle lane near the exit.','निकास के पास बीच की लेन में गहरा गड्ढा है।'],
 ['WATERLOGGING','Waterlogging','जलभराव','Water covers the road under the railway bridge.','रेलवे पुल के नीचे सड़क पर पानी भरा है।'],
 ['ROAD_CLOSED','Road closure','सड़क बंद','The road to Agra is closed at the junction.','चौराहे पर आगरा जाने वाली सड़क बंद है।'],
 ['LOW_VISIBILITY_INCIDENT','Low visibility','कम दृश्यता','Headlights are barely visible at the bend.','मोड़ पर गाड़ियों की लाइट मुश्किल से दिख रही है।'],
 ['SMOKE_DUST','Smoke or dust','धुआँ या धूल','Smoke is blowing across both lanes near the fields.','खेतों के पास दोनों लेन में धुआँ फैल रहा है।'],
 ['BREAKDOWN','Broken-down vehicle','खराब वाहन','A stalled truck is partly blocking the right lane.','खराब ट्रक ने दाईं लेन का कुछ हिस्सा रोक रखा है।'],
 ['ANIMALS','Animals on the road','सड़क पर जानवर','Cattle are crossing near the village entrance.','गाँव के प्रवेश पर मवेशी सड़क पार कर रहे हैं।'],
 ['DEBRIS','Debris or fallen tree','मलबा या गिरा पेड़','A fallen branch blocks the service lane.','गिरी हुई शाखा से सर्विस लेन बंद है।'],
 ['SLIPPERY','Slippery road','फिसलन','Oil is visible on the ramp toward the highway.','हाईवे के रैंप पर तेल फैला दिख रहा है।'],
 ['TRAFFIC','Traffic jam','ट्रैफिक जाम','Traffic is stopped just beyond the toll booths.','टोल बूथ के ठीक आगे ट्रैफिक रुका है।'],
 ['SIGNAL_OUT','Traffic lights out','ट्रैफिक सिग्नल खराब','The lights at the market crossing are off.','बाज़ार चौराहे की बत्तियाँ बंद हैं।'],
 ['OTHER','Other hazard','अन्य खतरा','Describe what you saw, the nearest landmark and the lane affected.','क्या देखा, पास की पहचान और प्रभावित लेन लिखें।']
];
export const choice = code => options.find(row=>row[0]===code);
