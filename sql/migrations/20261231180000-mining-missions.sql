-- +migrate Up
-- Fills in the mining missions, which were in the table without ore, rewards or
-- text. Ore and amounts are those of the real missions. Level 4 rewards are from
-- a player's list of the time; levels 1 to 3 are scaled from the one reward the
-- table had (29,000 ISK for 1,080 m3). The mission texts were written for this
-- server. The other rows are second copies of a mission and stay unused.
ALTER TABLE `qstMining`
    ADD COLUMN IF NOT EXISTS `rocks` tinyint(3) unsigned NOT NULL DEFAULT 1,
    ADD COLUMN IF NOT EXISTS `briefing` text DEFAULT NULL;

-- Mining missions ask for up to 40,000 units, more than a smallint holds.
ALTER TABLE `agtOffers`
    MODIFY COLUMN `courierAmount` int(10) unsigned NOT NULL DEFAULT 0;

UPDATE `qstMining` SET itemTypeID=28618, itemQty=3600, rocks=1, rewardISK=29000, bonusISK=29000, bonusTime=60,
    briefing='One of our survey ships clipped an asteroid and broke it loose from its orbit. It is drifting toward a shipping lane, and the insurers would like it gone before somebody hits it.<br><br>Mine the Augumene out of it before it gets there.<br><br>Bring 3,600 units of Augumene (1,080 m3) to me at this station. You need a mining laser or strip miner. When you accept, the site is added to your journal, and you can warp to it from there. You can make as many trips as you like, and the ore can wait in your hangar here.'
WHERE id=56873;
UPDATE `qstMining` SET itemTypeID=28618, itemQty=3600, rocks=1, rewardISK=29000, bonusISK=29000, bonusTime=60,
    briefing='Our scouts found an Augumene asteroid covered in scorch marks. Somebody was mining it and left in a hurry, and we would like to know why.<br><br>Our lab needs the ore itself to trace what happened. Go and get it.<br><br>Bring 3,600 units of Augumene (1,080 m3) to me at this station. You need a mining laser or strip miner. When you accept, the site is added to your journal, and you can warp to it from there. You can make as many trips as you like, and the ore can wait in your hangar here.'
WHERE id=56874;
UPDATE `qstMining` SET itemTypeID=28619, itemQty=1800, rocks=2, rewardISK=29000, bonusISK=29000, bonusTime=60,
    briefing='Our research team is running a series of tests on Mercium, and the last batch went up in smoke, along with most of the laboratory.<br><br>They insist the next attempt will go better. They need a fresh supply of the ore to prove it.<br><br>Bring 1,800 units of Mercium (1,080 m3) to me at this station. You need a mining laser or strip miner. When you accept, the site is added to your journal, and you can warp to it from there. You can make as many trips as you like, and the ore can wait in your hangar here.'
WHERE id=56883;
UPDATE `qstMining` SET itemTypeID=28617, itemQty=20000, rocks=2, rewardISK=54000, bonusISK=54000, bonusTime=60,
    briefing='I have an easy job for you, just right for getting to know each other. There are two Banidine asteroids nearby that nobody has claimed.<br><br>Banidine is not worth much, but one of our factories runs on it, and its stock is nearly out.<br><br>Bring 20,000 units of Banidine (2,000 m3) to me at this station. You need a mining laser or strip miner. When you accept, the site is added to your journal, and you can warp to it from there. You can make as many trips as you like, and the ore can wait in your hangar here.'
WHERE id=56871;
UPDATE `qstMining` SET itemTypeID=28617, itemQty=18000, rocks=10, rewardISK=48000, bonusISK=48000, bonusTime=120,
    briefing='A group of independent miners has been moving in on a Banidine field that belongs to us. They are gone for the moment, and I want the field worked out before they come back.<br><br>The rocks are small and there are a lot of them, so bring something that can move around.<br><br>Bring 18,000 units of Banidine (1,800 m3) to me at this station. You need a mining laser or strip miner. When you accept, the site is added to your journal, and you can warp to it from there. You can make as many trips as you like, and the ore can wait in your hangar here.'
WHERE id=57288;
UPDATE `qstMining` SET itemTypeID=1228, itemQty=2000, rocks=4, rewardISK=30000, bonusISK=30000, bonusTime=120,
    briefing='One of our data couriers hid an encrypted record inside a Scordite field when he was being followed. The chips are scattered through the rock, and there is no way to tell which piece holds what.<br><br>So we want all of it. Mine the Scordite and bring it here, and our technicians will do the rest.<br><br>Bring 2,000 units of Scordite (300 m3) to me at this station. You need a mining laser or strip miner. When you accept, the site is added to your journal, and you can warp to it from there. You can make as many trips as you like, and the ore can wait in your hangar here.'
WHERE id=57062;
UPDATE `qstMining` SET itemTypeID=28618, itemQty=7500, rocks=8, rewardISK=60000, bonusISK=60000, bonusTime=120,
    briefing='A construction crew is waiting for Augumene and their usual supplier has let them down. It is dull work in a messy field, but they pay for every day they stand still.<br><br>Get them their ore, and do not worry about leaving the place tidy.<br><br>Bring 7,500 units of Augumene (2,250 m3) to me at this station. You need a mining laser or strip miner. When you accept, the site is added to your journal, and you can warp to it from there. You can make as many trips as you like, and the ore can wait in your hangar here.'
WHERE id=56875;
UPDATE `qstMining` SET itemTypeID=28619, itemQty=10000, rocks=1, rewardISK=160000, bonusISK=160000, bonusTime=120,
    briefing='We found a large, rich Mercium asteroid and I would like us to have it before our competitors know it is there.<br><br>Mine what we need, bring it in, and please do not mention it to anyone on the way.<br><br>Bring 10,000 units of Mercium (6,000 m3) to me at this station. You need a mining laser or strip miner. When you accept, the site is added to your journal, and you can warp to it from there. You can make as many trips as you like, and the ore can wait in your hangar here.'
WHERE id=56878;
UPDATE `qstMining` SET itemTypeID=28620, itemQty=5000, rocks=1, rewardISK=160000, bonusISK=160000, bonusTime=120,
    briefing='Our sensors have been picking up strange readings from a single Lyavite asteroid. The scientists have six theories and no two of them agree.<br><br>The only way to settle it is to take the asteroid apart in the laboratory. That is where you come in.<br><br>Bring 5,000 units of Lyavite (6,000 m3) to me at this station. You need a mining laser or strip miner. When you accept, the site is added to your journal, and you can warp to it from there. You can make as many trips as you like, and the ore can wait in your hangar here.'
WHERE id=56881;
UPDATE `qstMining` SET itemTypeID=28619, itemQty=15000, rocks=1, rewardISK=240000, bonusISK=240000, bonusTime=180,
    briefing='A mining crew came back from a Mercium asteroid swearing that something inside it was moving. They refuse to go near it again.<br><br>I think they had been out there too long. Bring in the ore, and if anything in your cargo hold starts to move, I suppose I owe them an apology.<br><br>Bring 15,000 units of Mercium (9,000 m3) to me at this station. You need a mining laser or strip miner. When you accept, the site is added to your journal, and you can warp to it from there. You can make as many trips as you like, and the ore can wait in your hangar here.'
WHERE id=56919;
UPDATE `qstMining` SET itemTypeID=28618, itemQty=20000, rocks=10, rewardISK=160000, bonusISK=160000, bonusTime=180,
    briefing='There is an old Augumene field nearby that three crews have given up on, because the rocks are spread out and it takes forever to work through them.<br><br>We need the ore more than we need it quickly. Take your time and make the trips you need.<br><br>Bring 20,000 units of Augumene (6,000 m3) to me at this station. You need a mining laser or strip miner. When you accept, the site is added to your journal, and you can warp to it from there. You can make as many trips as you like, and the ore can wait in your hangar here.'
WHERE id=56916;
UPDATE `qstMining` SET itemTypeID=28617, itemQty=40000, rocks=6, rewardISK=107000, bonusISK=107000, bonusTime=180,
    briefing='One of our plants builds mining drones, and it uses Banidine by the shipload. A big order is due and the warehouse is empty.<br><br>The field I have for you is easy to work. There is just a lot of it to haul.<br><br>Bring 40,000 units of Banidine (4,000 m3) to me at this station. You need a mining laser or strip miner. When you accept, the site is added to your journal, and you can warp to it from there. You can make as many trips as you like, and the ore can wait in your hangar here.'
WHERE id=56915;
UPDATE `qstMining` SET itemTypeID=28617, itemQty=40000, rocks=6, rewardISK=107000, bonusISK=107000, bonusTime=180,
    briefing='Rogue drones have been feeding on a Banidine field of ours, and we have only just chased them off. If the ore stays where it is, they will be back.<br><br>Mine it out so there is nothing left for them to eat.<br><br>Bring 40,000 units of Banidine (4,000 m3) to me at this station. You need a mining laser or strip miner. When you accept, the site is added to your journal, and you can warp to it from there. You can make as many trips as you like, and the ore can wait in your hangar here.'
WHERE id=56913;
UPDATE `qstMining` SET itemTypeID=28621, itemQty=4500, rocks=1, rewardISK=240000, bonusISK=240000, bonusTime=180,
    briefing='A buyer has offered me a very good price for Pithix, and I may have told them that we already had it in stock.<br><br>We do not. There is a single Pithix asteroid nearby that would make an honest agent of me again.<br><br>Bring 4,500 units of Pithix (9,000 m3) to me at this station. You need a mining laser or strip miner. When you accept, the site is added to your journal, and you can warp to it from there. You can make as many trips as you like, and the ore can wait in your hangar here.'
WHERE id=56920;
UPDATE `qstMining` SET itemTypeID=28627, itemQty=10, rocks=2, rewardISK=290000, bonusISK=290000, bonusTime=180,
    briefing='A cooling system at one of our reactors is failing, and the engineers can only keep it going by packing it with Azure Ice. They have a few days left.<br><br>Two pieces of it are floating nearby. Harvest what they need before things warm up.<br><br>Bring 10 units of Azure Ice (10,000 m3) to me at this station. You need an ice harvester. When you accept, the site is added to your journal, and you can warp to it from there. You can make as many trips as you like, and the ore can wait in your hangar here.'
WHERE id=57174;
UPDATE `qstMining` SET itemTypeID=28622, itemQty=9000, rocks=1, rewardISK=1190000, bonusISK=1120000, bonusTime=240,
    briefing='A rival corporation has been showing off jewelry made of Green Arisite, and our directors have decided that they cannot live without it.<br><br>It is a silly reason to mine an asteroid this size, but the budget is real. Please go and get it.<br><br>Bring 9,000 units of Green Arisite (45,000 m3) to me at this station. You need a mining laser or strip miner. When you accept, the site is added to your journal, and you can warp to it from there. You can make as many trips as you like, and the ore can wait in your hangar here.'
WHERE id=56930;
UPDATE `qstMining` SET itemTypeID=28627, itemQty=20, rocks=1, rewardISK=583000, bonusISK=479000, bonusTime=240,
    briefing='A client of ours is opening a resort and wants the real thing in the ice bar, not something out of a machine. Azure Ice, and a lot of it.<br><br>We found a good block of it. Harvest it and bring it here before the opening night.<br><br>Bring 20 units of Azure Ice (20,000 m3) to me at this station. You need an ice harvester. When you accept, the site is added to your journal, and you can warp to it from there. You can make as many trips as you like, and the ore can wait in your hangar here.'
WHERE id=56924;
UPDATE `qstMining` SET itemTypeID=28623, itemQty=5600, rocks=1, rewardISK=975000, bonusISK=924000, bonusTime=240,
    briefing='One of our stations is being expanded, and its smelters have been eating through Oeryl faster than anybody planned for.<br><br>There is one very large asteroid of it nearby. Mine it and keep the smelters fed.<br><br>Bring 5,600 units of Oeryl (44,800 m3) to me at this station. You need a mining laser or strip miner. When you accept, the site is added to your journal, and you can warp to it from there. You can make as many trips as you like, and the ore can wait in your hangar here.'
WHERE id=56929;
UPDATE `qstMining` SET itemTypeID=28629, itemQty=425, rocks=1, rewardISK=928000, bonusISK=1080000, bonusTime=240,
    briefing='A medical laboratory needs Gamboge Cytoserocin for a new treatment, and its supply has dried up. We found a pocket of the gas that nobody has registered.<br><br>It has to be drawn off with a gas harvester. An ordinary mining laser will do nothing with it.<br><br>Bring 425 units of Gamboge Cytoserocin (4,250 m3) to me at this station. You need a gas cloud harvester. When you accept, the site is added to your journal, and you can warp to it from there. You can make as many trips as you like, and the ore can wait in your hangar here.'
WHERE id=56934;
UPDATE `qstMining` SET itemTypeID=28624, itemQty=2800, rocks=2, rewardISK=960000, bonusISK=1020000, bonusTime=240,
    briefing='Geodite is ugly on the outside, but cut it open and collectors will pay a fortune for what is in the middle. Our gemologists want a full load to work with.<br><br>Bring them the ore whole, and leave the cutting to them.<br><br>Bring 2,800 units of Geodite (44,800 m3) to me at this station. You need a mining laser or strip miner. When you accept, the site is added to your journal, and you can warp to it from there. You can make as many trips as you like, and the ore can wait in your hangar here.'
WHERE id=56928;
UPDATE `qstMining` SET itemTypeID=28628, itemQty=20, rocks=1, rewardISK=594000, bonusISK=579000, bonusTime=240,
    briefing='An artist has been hired to build a monument of Crystalline Icicle for one of our stations. I am told it will be breathtaking for as long as the heating stays off.<br><br>The ice is floating nearby. Harvest it and bring it here.<br><br>Bring 20 units of Crystalline Icicle (20,000 m3) to me at this station. You need an ice harvester. When you accept, the site is added to your journal, and you can warp to it from there. You can make as many trips as you like, and the ore can wait in your hangar here.'
WHERE id=56923;
UPDATE `qstMining` SET itemTypeID=28630, itemQty=425, rocks=1, rewardISK=716000, bonusISK=789000, bonusTime=240,
    briefing='Rogue drones have been gathering around a cloud of Chartreuse Cytoserocin, and we would very much like to know what they see in it. They are elsewhere at the moment.<br><br>Draw off the gas with a gas harvester and bring it to us. A mining laser will not work on it.<br><br>Bring 425 units of Chartreuse Cytoserocin (4,250 m3) to me at this station. You need a gas cloud harvester. When you accept, the site is added to your journal, and you can warp to it from there. You can make as many trips as you like, and the ore can wait in your hangar here.'
WHERE id=56752;
UPDATE `qstMining` SET itemTypeID=28625, itemQty=2800, rocks=8, rewardISK=826000, bonusISK=977000, bonusTime=240,
    briefing='Every prospector talks about the big one. Ours actually found it, a whole field of Polygypsum that is not on any chart.<br><br>We want it in our warehouse before it is on everybody''s chart. Expect to make several trips.<br><br>Bring 2,800 units of Polygypsum (44,800 m3) to me at this station. You need a mining laser or strip miner. When you accept, the site is added to your journal, and you can warp to it from there. You can make as many trips as you like, and the ore can wait in your hangar here.'
WHERE id=56927;
UPDATE `qstMining` SET itemTypeID=28622, itemQty=4200, rocks=1, rewardISK=900000, bonusISK=832000, bonusTime=240,
    briefing='One of our prospectors reported a huge Gneiss asteroid and sold us the claim. It turns out that it is not Gneiss at all. It is Green Arisite, which is a good deal more interesting.<br><br>Please bring it in before they notice their mistake.<br><br>Bring 4,200 units of Green Arisite (21,000 m3) to me at this station. You need a mining laser or strip miner. When you accept, the site is added to your journal, and you can warp to it from there. You can make as many trips as you like, and the ore can wait in your hangar here.'
WHERE id=56931;

-- +migrate Down
DELETE FROM `agtOffers` WHERE typeID=5;
ALTER TABLE `agtOffers`
    MODIFY COLUMN `courierAmount` smallint(6) NOT NULL DEFAULT 0;
ALTER TABLE `qstMining`
    DROP COLUMN IF EXISTS `briefing`,
    DROP COLUMN IF EXISTS `rocks`;
UPDATE `qstMining` SET itemTypeID=0, rewardISK=0, bonusISK=0, bonusTime=0 WHERE id IN (56873,56874,56883,56871,57288,57062,56875,56878,56881,56919,56916,56915,56913,56920,57174,56930,56924,56929,56934,56928,56923,56752,56927,56931);
UPDATE `qstMining` SET rewardISK=29000, bonusISK=29000 WHERE id=56874;
UPDATE `qstMining` SET itemQty=1080 WHERE id IN (56873,56874,56883);
UPDATE `qstMining` SET itemQty=2000 WHERE id IN (56871);
UPDATE `qstMining` SET itemQty=1800 WHERE id IN (57288);
UPDATE `qstMining` SET itemQty=299 WHERE id IN (57062);
UPDATE `qstMining` SET itemQty=2250 WHERE id IN (56875);
UPDATE `qstMining` SET itemQty=6000 WHERE id IN (56878,56881,56916);
UPDATE `qstMining` SET itemQty=9000 WHERE id IN (56919,56920);
UPDATE `qstMining` SET itemQty=4000 WHERE id IN (56915,56913);
UPDATE `qstMining` SET itemQty=10000 WHERE id IN (57174);
UPDATE `qstMining` SET itemQty=45000 WHERE id IN (56930,56931);
UPDATE `qstMining` SET itemQty=20000 WHERE id IN (56924,56923);
UPDATE `qstMining` SET itemQty=44800 WHERE id IN (56929,56928,56927);
UPDATE `qstMining` SET itemQty=4250 WHERE id IN (56934,56752);
