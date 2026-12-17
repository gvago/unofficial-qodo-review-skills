public inherited sharing class ContactSelector {
    public static Contact selectPrimaryForAccount(Id accountId) {
        List<Contact> contacts = [
            SELECT Id, AccountId, Name, Email
            FROM Contact
            WHERE AccountId = :accountId AND Is_Primary__c = true
            WITH USER_MODE
            ORDER BY CreatedDate
            LIMIT 1
        ];
        return contacts.isEmpty() ? null : contacts[0];
    }

    public static List<Contact> selectPrimaryByAccountIds(Set<Id> accountIds) {
        return [
            SELECT Id, AccountId, Name, Email
            FROM Contact
            WHERE AccountId IN :accountIds AND Is_Primary__c = true
            WITH USER_MODE
            ORDER BY CreatedDate
        ];
    }
}
