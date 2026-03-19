# IP Media Protocol Summary

## Communication
- **Protocol**: HTTP/1.1 or 1.0
- **Format**: XML
- **Authentication**: Likely Basic Auth (admin:admin by default)

## Key Endpoints

### Face Management
- **Add Person**: `/FaceGroup/AddPersonInfoAndFaceImage`
  - Input: `<PersonFaceImageInfo>` (XML)
  - Fields: `PersonID`, `Name`, `CardNo`, `IDCard`, `GroupType`, `FaceImage` (base64)
- **Delete Person**: `/FaceGroup/DeletePersonList`
  - Input: `<DeletePersonList>` with `<PersonID>`

### Recognition Records
- **Query Records**: `/FaceRecognition/QueryRecordList`
  - Input: `<QueryRecordCondition>`
  - Returns: `<RecordList>` with details like `PersonName`, `IdentifyTime`, `Similarity`, `SnapImage`

### Access Control
- **Remote Open**: `/FaceReco/ChannelID/RemoteOpenDoorCfg`
  - Used for triggering the door from the soft bridge if needed.

## Synchronization Strategy
1. **Bridge** will poll `/FaceRecognition/QueryRecordList` periodically (e.g., every 5-10 seconds).
2. **Bridge** will receive face sync requests from the management server and call `/FaceGroup/AddPersonInfoAndFaceImage`.
3. **Log Conversion**: JSON from management server <-> XML for Hardware.
