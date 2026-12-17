public inherited sharing class AccountSelector {
    public static List<Account> selectByIds(Set<Id> accountIds) {
        return [
            SELECT Id, Name, Customer_Since__c
            FROM Account
            WHERE Id IN :accountIds
            WITH USER_MODE
        ];
    }
}
